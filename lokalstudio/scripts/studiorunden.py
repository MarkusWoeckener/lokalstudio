"""Declared image samples, selection of usable versions and progress in the film journal."""

import json
import hashlib
import io
import math
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageOps
from plan_fields import plan_fields, rename_fields
from image_region import pixel_edges
from studio import digest, new_path


ROUTES = {
    "blenderfilm": ["run_tool.py production plan --briefing", "run_tool.py film-workshop shooting-plan", "studio.py render", "studio.py cut"],
    "webfilm": ["web/render.mjs", "studio.py cut"],
    "modell": ["run_tool.py model-plan", "run_tool.py shape-study", "run_tool.py image-review model"],
    "unreal": ["run_tool.py production plan", "unreal_render.py", "run_tool.py engine-measure"],
    "unity": ["run_tool.py production plan", "engine_unity.py", "run_tool.py engine-measure"],
    "webansicht": ["studio.py asset", "web/index.html", "web/budget.mjs"],
}
METRICS = {"helligkeit", "kontrast", "schaerfe", "kantendichte"}


PRODUCT_NAMES = {"model": "modell", "web-view": "webansicht", "blender-film": "blenderfilm", "web-film": "webfilm"}
BRIEF_FIELDS = {"product": "produkt", "goal": "ziel", "subject": "motiv", "asset": "bestand",
               "references": "referenzen", "round_budget": "rundenbudget", "quality": "qualitaet"}
SHOT_FIELDS = {"risk": "risiko", "question": "frage", "limits": "grenzen"}
LIMIT_FIELDS = {"brightness": "helligkeit", "contrast": "kontrast", "sharpness": "schaerfe", "edge_density": "kantendichte"}
QUALITY_FIELDS = {"scale": "skala", "resolution": "bildgroesse", "view_transform": "farbansicht", "exposure": "belichtung"}


def brief_fields(plan, *, english):
    """Translate only schema fields. Shot IDs, reference paths and user text stay literal."""
    def names(mapping):
        return {v: k for k, v in mapping.items()} if english else mapping

    product_key, quality_key, limits_key = ("product", "quality", "limits") if english else ("produkt", "qualitaet", "grenzen")
    plan = rename_fields(plan, names(BRIEF_FIELDS))
    plan[product_key] = names(PRODUCT_NAMES).get(plan[product_key], plan[product_key])
    if quality_key in plan:
        plan[quality_key] = rename_fields(plan[quality_key], names(QUALITY_FIELDS))
    shots = []
    for shot in plan["shots"]:
        shot = rename_fields(shot, names(SHOT_FIELDS))
        shot[limits_key] = rename_fields(shot[limits_key], names(LIMIT_FIELDS))
        shots.append(shot)
    plan["shots"] = shots
    return plan


def arguments(sub):
    intake = sub.add_parser("intake", aliases=["aufnahme"], help="Create an editable brief with a local tool workflow and an initial trial.")
    intake.add_argument("ausgabe", metavar="output")
    intake.add_argument("--product", "--produkt", dest="produkt", choices=["auto", *PRODUCT_NAMES, *ROUTES], default="auto")
    intake.add_argument("--asset", "--bestand", dest="bestand", type=Path, help="Existing model, film or project")
    intake.add_argument("--reference", "--referenz", dest="referenz", action="append", default=[], help="Local photo/video or source URL")
    intake.add_argument("--goal", "--ziel", dest="ziel", default="Show the shape and surface clearly in the first view.")
    intake.add_argument("--subject", "--motiv", dest="motiv", default="Free-form study")
    sub.add_parser("progress", aliases=["fortschritt"])
    director = sub.add_parser("direction-note", aliases=["regienotiz"])
    director.set_defaults(action="regienotiz")
    director.add_argument("--shot", required=True)
    director.add_argument("text")
    sample = sub.add_parser("probe", help="Check an image variant against the declared limits.")
    sample.add_argument("shot")
    sample.add_argument("bild", metavar="image", type=Path)
    sample.add_argument("--render-report", "--renderbericht", dest="renderbericht", type=Path)
    sample.add_argument("--resolved", "--erledigt", dest="erledigt", action="append", type=int, default=[])
    series = sub.add_parser("probe-list", aliases=["probenliste"], help="Check existing variants until one passes or the round limit is reached.")
    series.set_defaults(action="probenliste")
    series.add_argument("liste", metavar="list", type=Path)


def route(product, goal, asset, references):
    suffix = asset.suffix.casefold() if asset else ""
    if product == "auto":
        words = goal.casefold()
        for name, terms in [("unreal", ("unreal",)), ("unity", ("unity",)), ("webfilm", ("webfilm","web-film")),
                            ("webansicht", ("interaktiv","interactive","webansicht","web-3d")), ("blenderfilm", ("film","video")),
                            ("modell", ("model","figur","skulptur","rekonstru"))]:
            if any(term in words for term in terms):
                product = name
                break
        else:
            product = {".blend":"modell", ".fbx":"modell", ".obj":"modell", ".glb":"webansicht",
                       ".uproject":"unreal", ".unity":"unity"}.get(suffix, "blenderfilm")
    steps = list(ROUTES[product])
    if product == "blenderfilm" and asset and suffix in {".mp4",".mov",".webm",".mkv"}:
        steps = ["run_tool.py image-direction reference-direction", "run_tool.py film-workshop shot-list", "run_tool.py film-check"]
    elif product == "modell" and references:
        steps = ["run_tool.py model-plan", "run_tool.py photo-camera", "run_tool.py fit", "run_tool.py image-review views"]
    elif product == "modell" and suffix == ".blend":
        steps = ["studio.py views", "run_tool.py model-plan", "run_tool.py fit", "run_tool.py image-review model"]
    elif product == "blenderfilm" and suffix == ".blend":
        steps = ["run_tool.py production plan --briefing", "run_tool.py film-workshop shooting-plan --preview", "studio.py render", "studio.py cut"]
    return product, steps


def intake(a):
    dest = new_path(a.ausgabe)
    asset = a.bestand.resolve(strict=True) if a.bestand else None
    refs = []
    for spec in a.referenz:
        if urlsplit(spec).scheme in {"https","http"} and urlsplit(spec).netloc:
            refs.append(spec)
        else:
            refs.append(str(Path(spec).resolve(strict=True)))
    product, steps = route(PRODUCT_NAMES.get(a.produkt, a.produkt), a.ziel, asset, refs)
    plan = dict(produkt=product, ziel=a.ziel, motiv=a.motiv, look="Outline and surface detail",
                bestand=str(asset) if asset else None, referenzen=refs, rundenbudget=4, shots=[dict(id="ansicht", risiko=1,
                frage="Is the outline distinct from the background?", grenzen={"kontrast": [12, 125]})])
    filename = "auftrag.json"
    if a.action == "intake":
        filename = "brief.json"
        plan = brief_fields(plan, english=True)
        plan["shots"][0]["id"] = "view"
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "aufnahme"
        stage.mkdir()
        (stage / filename).write_text(json.dumps(plan, ensure_ascii=False, indent=2), "utf8")
        (stage / "Briefing.txt").write_text(
            f"{a.motiv}\n{a.ziel}\n\nTools\n" + "\n".join(steps) +
            "\n\nBefore the first trial\nWhich part is most uncertain? Which visible feature must "
            "each shot show? Which reference and visual effect are intended, and how many rounds are available? "
            f"You can edit the starting values in {filename}.\n", "utf8")
        stage.rename(dest)
    print(dest / filename)


def declared(path):
    source = json.loads(path.read_text("utf-8-sig"))
    plan = brief_fields(source, english=False)
    if "product" in source:
        plan["brief_language"] = "en"
    if plan["produkt"] not in ROUTES or not all(isinstance(plan[k], str) and plan[k].strip() for k in ("ziel", "look")):
        raise ValueError("Check the product, goal and look.")
    if type(plan["rundenbudget"]) is not int or plan["rundenbudget"] < 1:
        raise ValueError("Specify a positive round budget.")
    shots = plan["shots"]
    if not shots or len({s["id"] for s in shots}) != len(shots):
        raise ValueError("Provide at least one shot with a unique ID.")
    for s in shots:
        if (not s["id"].strip() or not s["frage"].strip() or not s["grenzen"] or
                type(s["risiko"]) is not int or s["risiko"] < 0 or set(s["grenzen"]) - METRICS):
            raise ValueError("Provide a shot ID, risk, review question and known metrics.")
        for lo, hi in s["grenzen"].values():
            if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
                raise ValueError("The measurement range must be finite and ordered.")
        if "region" in s and (len(s["region"]) != 4 or not all(type(i) is int for i in s["region"])):
            raise ValueError("Specify pixel edges x0,y0,x1,y1. Right and bottom are exclusive.")
    quality = plan.get("qualitaet", {})
    if set(quality) - {"engine", "skala", "samples", "bildgroesse", "farbansicht", "look", "belichtung", "gamma"}:
        raise ValueError("Unknown quality field.")
    plan["quellen"] = []
    for entry in plan.get("referenzen", []):
        if urlsplit(entry).scheme in {"https","http"} and urlsplit(entry).netloc:
            plan["quellen"].append(dict(url=entry, stand="als Verweis erfasst"))
            continue
        source = (path.parent / entry).resolve(strict=True)
        plan["quellen"].append(dict(datei=str(source), sha256=digest(source)))
    asset = (path.parent / plan["bestand"]).resolve(strict=True) if plan.get("bestand") else None
    if asset:
        plan["bestand_sha256"] = digest(asset)
    plan["werkzeugweg"] = route(plan["produkt"], plan["ziel"], asset, plan.get("referenzen", []))[1]
    plan["auftrag_sha256"] = digest(path)
    return plan


def current(db):
    row = db.execute("select payload from events where action='start' order by seq limit 1").fetchone()
    return json.loads(row[0]).get("auftrag") if row else None


def status(db, plan, root):
    shots = {s["id"]: s for s in plan["shots"]}
    selected, notes, count = {}, {}, 0
    for seq, action, raw in db.execute("select seq,action,payload from events where action in ('probe','regienotiz') order by seq"):
        value = json.loads(raw)
        if action == "regienotiz":
            notes[seq] = value
            selected.pop(value["shot"], None)
        else:
            count += 1
            if value["bestanden"]:
                for key in value["erledigt"]:
                    notes.pop(key, None)
                selected[value["shot"]] = dict(nr=seq, bild=value["bild"], sha256=value["sha256"])
                if "gesichert" in value:
                    selected[value["shot"]]["gesichert"] = value["gesichert"]
    stale = []
    for shot, best in list(selected.items()):
        paths = {root / best[k] for k in ("bild","gesichert") if k in best}
        if any(not path.is_file() or digest(path) != best["sha256"] for path in paths):
            stale.append(shot)
            del selected[shot]
    for ref in plan["quellen"]:
        if "datei" not in ref:
            continue
        path = Path(ref["datei"])
        if not path.is_file() or digest(path) != ref["sha256"]:
            stale.append("Source: " + str(path))
    open_shots = sorted((s for s in shots if s not in selected or any(n["shot"] == s for n in notes.values())),
                        key=lambda s: -shots[s]["risiko"])
    available = max(0, plan["rundenbudget"] - count)
    state = "erfüllt" if not open_shots and not stale else "Budget erreicht" if not available else "offen"
    return dict(status=state, fokus=open_shots[0] if open_shots else None, runden=count,
                verbleibend=available, keeper=selected, offene_regie=notes, geaenderte_belege=stale)


def measured(path, box):
    import numpy as np
    with Image.open(path) as src:
        im = ImageOps.exif_transpose(src).convert("RGBA")
        if box is not None:
            im = im.crop(pixel_edges(im.size, box))
        # Transparent RGB values must not contribute invisible evidence.
        matte = Image.new("RGBA", im.size, (128,128,128,255))
        lum = np.asarray(Image.alpha_composite(matte, im).convert("L"), dtype=float)
    if min(lum.shape) < 3:
        raise ValueError("The measurement region needs at least 3 × 3 pixels.")
    mid = lum[1:-1,1:-1]
    lap = lum[:-2,1:-1] + lum[2:,1:-1] + lum[1:-1,:-2] + lum[1:-1,2:] - 4 * mid
    dx = (lum[1:-1,2:] - lum[1:-1,:-2]) / 2
    dy = (lum[2:,1:-1] - lum[:-2,1:-1]) / 2
    return dict(helligkeit=float(lum.mean()), kontrast=float(lum.std()), schaerfe=float(lap.var()),
                kantendichte=float(np.mean(np.hypot(dx,dy) >= 16)))


def append(db, action, data):
    db.execute("insert into events(time,action,payload) values(?,?,?)",
               (datetime.now(timezone.utc).isoformat(), action, json.dumps(data, ensure_ascii=False)))


def sample(db, plan, root, shot, image, render_report, close):
    state = status(db, plan, root)
    if not state["verbleibend"]:
        raise ValueError("The declared round budget has been exhausted.")
    if not state["runden"] and shot != state["fokus"]:
        raise ValueError(f"Focus the first trial on the highest declared risk: {state['fokus']}.")
    item = next((s for s in plan["shots"] if s["id"] == shot), None)
    if not item:
        raise ValueError("Unknown shot: " + shot)
    if any(i not in state["offene_regie"] or state["offene_regie"][i]["shot"] != shot for i in close):
        raise ValueError("The direction note is missing or belongs to a different shot.")
    raw = image.read_bytes()
    metrics = measured(io.BytesIO(raw), item.get("region"))
    sha = hashlib.sha256(raw).hexdigest()
    issues = [k for k, (lo,hi) in item["grenzen"].items() if not lo <= metrics[k] <= hi]
    qualities = {}
    if render_report:
        rendered = json.loads(render_report.read_text("utf8"))
        frame = next((r for r in rendered.get("bildbelege", []) if r["sha256"] == sha), None)
        if frame is None:
            raise ValueError("The quality report belongs to a different image or lacks an image checksum.")
        qualities = frame["qualitaet"]
    for key, target in plan.get("qualitaet", {}).items():
        if qualities.get(key) != target:
            issues.append("Quality: " + key)
    try:
        file = os.path.relpath(image.resolve(strict=True), root)
    except ValueError:  # Different Windows volumes.
        file = str(image.resolve(strict=True))
    result = dict(shot=shot, bild=file, sha256=sha, messung=metrics, qualitaet=qualities, befunde=issues,
                  bestanden=not issues, erledigt=close if not issues else [])
    if not issues:
        journal = Path(db.execute("pragma database_list").fetchone()[2])
        folder = root / (journal.name + ".bilder")
        folder.mkdir(exist_ok=True)
        keeper = folder / (sha + image.suffix.lower())
        if not keeper.exists():
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                copy = Path(tmp) / "bild"
                copy.write_bytes(raw)
                copy.replace(keeper)
        elif digest(keeper) != sha:
            raise ValueError("Saved image does not match its checksum.")
        result["gesichert"] = str(keeper.relative_to(root))
    append(db, "probe", result)
    return result


def run(db, a):
    root = a.journal.resolve().parent
    plan = current(db)
    if not plan:
        raise ValueError("This journal mode requires a production brief created with start --brief.")
    db.execute("begin immediate")
    if a.action == "regienotiz":
        if a.shot not in {s["id"] for s in plan["shots"]} or not a.text.strip():
            raise ValueError("Specify the shot and the wording of the direction note.")
        append(db, a.action, dict(shot=a.shot, text=a.text))
    elif a.action == "probe":
        result = sample(db, plan, root, a.shot, a.bild, a.renderbericht, a.erledigt)
        if plan.get("brief_language") == "en":
            shot = next(item for item in brief_fields(plan, english=True)["shots"] if item["id"] == a.shot)
            metrics = {internal: public for public, internal in LIMIT_FIELDS.items()}
            result = {"shot": a.shot, "passed": result["bestanden"], "limits": shot["limits"],
                      "measurements": rename_fields(result["messung"], metrics),
                      "findings": [metrics.get(issue, issue) for issue in result["befunde"]]}
        print(json.dumps(result, ensure_ascii=False))
    elif a.action == "probenliste":
        entries = plan_fields(json.loads(a.liste.read_text("utf-8-sig")), 'variants')
        if not isinstance(entries,list) or not entries:
            raise ValueError("Provide at least one variant as a list.")
        while entries:
            state = status(db,plan,root)
            if state["status"] != "offen":
                break
            i = next((i for i,v in enumerate(entries) if v["shot"] == state["fokus"]), None)
            if i is None:
                break
            v = entries.pop(i)
            report = a.liste.parent / v["renderbericht"] if v.get("renderbericht") else None
            sample(db,plan,root,v["shot"],a.liste.parent / v["bild"],report,v.get("erledigt",[]))
    state = status(db,plan,root)
    display = state
    if a.action == "progress" or (a.action == "probe" and plan.get("brief_language") == "en"):
        display = {
            "status": {"offen": "open", "erfüllt": "complete", "Budget erreicht": "budget exhausted"}[state["status"]],
            "next_shot": state["fokus"], "rounds_used": state["runden"], "rounds_left": state["verbleibend"],
            "accepted_shots": list(state["keeper"]), "open_notes": state["offene_regie"],
            "changed_evidence": state["geaenderte_belege"],
        }
    print(json.dumps(display, ensure_ascii=False, indent=2))
    return 0 if a.action == "regienotiz" or state["status"] == "erfüllt" else 2
