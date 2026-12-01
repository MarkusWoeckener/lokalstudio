"""Deklarierte Bildproben, Auswahl verwendbarer Stände und Fortschritt im Filmjournal."""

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
from studio import digest, new_path


ROUTES = {
    "blenderfilm": ["produktion.py plan --briefing", "atelier.py drehplan", "studio.py render", "studio.py cut"],
    "webfilm": ["web/render.mjs", "studio.py cut"],
    "modell": ["modellplan.py", "formstudie.py", "abnahme.py modell"],
    "unreal": ["produktion.py plan", "unreal_render.py", "engine_messung.py"],
    "unity": ["produktion.py plan", "engine_unity.py", "engine_messung.py"],
    "webansicht": ["studio.py asset", "web/index.html", "web/budget.mjs"],
}
METRICS = {"helligkeit", "kontrast", "schaerfe", "kantendichte"}


def arguments(sub):
    intake = sub.add_parser("aufnahme", help="Editierbarer Auftrag mit lokalem Werkzeugweg und Startprobe.")
    intake.add_argument("ausgabe")
    intake.add_argument("--produkt", choices=["auto", *ROUTES], default="auto")
    intake.add_argument("--bestand", type=Path, help="Vorhandenes Modell, Film oder Projekt")
    intake.add_argument("--referenz", action="append", default=[], help="Lokales Foto/Video oder Quellen-URL")
    intake.add_argument("--ziel", default="Form und sichtbare Oberfläche in der ersten Ansicht lesbar machen.")
    intake.add_argument("--motiv", default="Freie Formstudie")
    sub.add_parser("fortschritt")
    director = sub.add_parser("regienotiz")
    director.add_argument("--shot", required=True)
    director.add_argument("text")
    sample = sub.add_parser("probe", help="Eine Bildvariante gegen die deklarierten Grenzen prüfen.")
    sample.add_argument("shot")
    sample.add_argument("bild", type=Path)
    sample.add_argument("--renderbericht", type=Path)
    sample.add_argument("--erledigt", action="append", type=int, default=[])
    series = sub.add_parser("probenliste", help="Vorhandene Varianten bis zur Erfüllung oder Rundengrenze prüfen.")
    series.add_argument("liste", type=Path)


def route(product, goal, asset, references):
    suffix = asset.suffix.casefold() if asset else ""
    if product == "auto":
        words = goal.casefold()
        for name, terms in [("unreal", ("unreal",)), ("unity", ("unity",)), ("webfilm", ("webfilm","web-film")),
                            ("webansicht", ("interaktiv","webansicht","web-3d")), ("blenderfilm", ("film","video")),
                            ("modell", ("modell","figur","skulptur","rekonstru"))]:
            if any(term in words for term in terms):
                product = name
                break
        else:
            product = {".blend":"modell", ".fbx":"modell", ".obj":"modell", ".glb":"webansicht",
                       ".uproject":"unreal", ".unity":"unity"}.get(suffix, "blenderfilm")
    steps = list(ROUTES[product])
    if product == "blenderfilm" and asset and suffix in {".mp4",".mov",".webm",".mkv"}:
        steps = ["bildregie.py referenzregie", "atelier.py shotliste", "filmpruefung.py"]
    elif product == "modell" and references:
        steps = ["modellplan.py", "fotokamera.py", "passform.py", "abnahme.py ansichten"]
    elif product == "modell" and suffix == ".blend":
        steps = ["studio.py views", "modellplan.py", "passform.py", "abnahme.py modell"]
    elif product == "blenderfilm" and suffix == ".blend":
        steps = ["produktion.py plan --briefing", "atelier.py drehplan --vorschau", "studio.py render", "studio.py cut"]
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
    product, steps = route(a.produkt, a.ziel, asset, refs)
    plan = dict(produkt=product, ziel=a.ziel, motiv=a.motiv, look="Kontur und Oberflächendetail",
                bestand=str(asset) if asset else None, referenzen=refs, rundenbudget=4, shots=[dict(id="ansicht", risiko=1,
                frage="Ist die Kontur vom Hintergrund getrennt?", grenzen={"kontrast": [12, 125]})])
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "aufnahme"
        stage.mkdir()
        (stage / "auftrag.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), "utf8")
        (stage / "Briefing.txt").write_text(
            f"{a.motiv}\n{a.ziel}\n\nWerkzeugweg\n" + "\n".join(steps) +
            "\n\nVor der ersten Probe\nWelcher Teil ist am unsichersten? Welche sichtbare Eigenschaft muss "
            "je Einstellung erfüllt sein? Welche Referenz, Bildwirkung und wie viele Runden stehen zur Verfügung? "
            "Die Werte in auftrag.json sind editierbare Ausgangswerte.\n", "utf8")
        stage.rename(dest)
    print(dest / "auftrag.json")


def declared(path):
    plan = json.loads(path.read_text("utf-8-sig"))
    if plan["produkt"] not in ROUTES or not all(isinstance(plan[k], str) and plan[k].strip() for k in ("ziel", "look")):
        raise ValueError("Produkt, Ziel und Look prüfen.")
    if type(plan["rundenbudget"]) is not int or plan["rundenbudget"] < 1:
        raise ValueError("Positives Rundenbudget angeben.")
    shots = plan["shots"]
    if not shots or len({s["id"] for s in shots}) != len(shots):
        raise ValueError("Mindestens eine Einstellung mit eindeutiger ID erforderlich.")
    for s in shots:
        if (not s["id"].strip() or not s["frage"].strip() or not s["grenzen"] or
                type(s["risiko"]) is not int or s["risiko"] < 0 or set(s["grenzen"]) - METRICS):
            raise ValueError("Einstellungs-ID, Risiko, Prüffrage und bekannte Messgrößen angeben.")
        for lo, hi in s["grenzen"].values():
            if not (math.isfinite(lo) and math.isfinite(hi) and lo <= hi):
                raise ValueError("Messbereich muss endlich und geordnet sein.")
        if "region" in s and (len(s["region"]) != 4 or not all(type(i) is int for i in s["region"])):
            raise ValueError("Region als vier Pixelkoordinaten x0,y0,x1,y1 angeben.")
    quality = plan.get("qualitaet", {})
    if set(quality) - {"engine", "skala", "samples", "bildgroesse", "farbansicht", "look", "belichtung", "gamma"}:
        raise ValueError("Unbekanntes Qualitätsfeld.")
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
            stale.append("Quelle: " + str(path))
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
            x, y, right, bottom = box
            if not (0 <= x < right <= im.width and 0 <= y < bottom <= im.height):
                raise ValueError("Messregion liegt außerhalb des Belegbildes.")
            im = im.crop(box)
        # Transparent RGB values must not contribute invisible evidence.
        matte = Image.new("RGBA", im.size, (128,128,128,255))
        lum = np.asarray(Image.alpha_composite(matte, im).convert("L"), dtype=float)
    if min(lum.shape) < 3:
        raise ValueError("Die Messregion braucht mindestens 3 × 3 Bildpunkte.")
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
        raise ValueError("Deklariertes Rundenbudget ist ausgeschöpft.")
    if not state["runden"] and shot != state["fokus"]:
        raise ValueError(f"Erste Probe auf das höchste deklarierte Risiko richten: {state['fokus']}.")
    item = next((s for s in plan["shots"] if s["id"] == shot), None)
    if not item:
        raise ValueError("Unbekannte Einstellung: " + shot)
    if any(i not in state["offene_regie"] or state["offene_regie"][i]["shot"] != shot for i in close):
        raise ValueError("Regienotiz fehlt oder gehört zu einer anderen Einstellung.")
    raw = image.read_bytes()
    metrics = measured(io.BytesIO(raw), item.get("region"))
    sha = hashlib.sha256(raw).hexdigest()
    issues = [k for k, (lo,hi) in item["grenzen"].items() if not lo <= metrics[k] <= hi]
    qualities = {}
    if render_report:
        rendered = json.loads(render_report.read_text("utf8"))
        frame = next((r for r in rendered.get("bildbelege", []) if r["sha256"] == sha), None)
        if frame is None:
            raise ValueError("Qualitätsbericht gehört zu einem anderen Bild oder enthält keine Bildprüfsumme.")
        qualities = frame["qualitaet"]
    for key, target in plan.get("qualitaet", {}).items():
        if qualities.get(key) != target:
            issues.append("Qualität: " + key)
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
            raise ValueError("Gesicherter Bildstand stimmt nicht mit seiner Prüfsumme überein.")
        result["gesichert"] = str(keeper.relative_to(root))
    append(db, "probe", result)
    return result


def run(db, a):
    root = a.journal.resolve().parent
    plan = current(db)
    if not plan:
        raise ValueError("Dieser Journalmodus benötigt einen mit start --auftrag angelegten Produktionsauftrag.")
    db.execute("begin immediate")
    if a.action == "regienotiz":
        if a.shot not in {s["id"] for s in plan["shots"]} or not a.text.strip():
            raise ValueError("Einstellung und Regiewortlaut angeben.")
        append(db, a.action, dict(shot=a.shot, text=a.text))
    elif a.action == "probe":
        print(json.dumps(sample(db,plan,root,a.shot,a.bild,a.renderbericht,a.erledigt), ensure_ascii=False))
    elif a.action == "probenliste":
        entries = json.loads(a.liste.read_text("utf-8-sig"))
        if not isinstance(entries,list) or not entries:
            raise ValueError("Mindestens eine Variante als Liste angeben.")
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
    print(json.dumps(state, ensure_ascii=False, indent=2))
    return 0 if a.action == "regienotiz" or state["status"] == "erfüllt" else 2
