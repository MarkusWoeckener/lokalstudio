"""Lokale Blindprüfung, Bildfolgen- und Blender-Modellabnahme."""
import argparse
import hashlib
import io
import json
import math
import random
import secrets
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from studio import digest, ffmpeg, new_path, run_blender

PROFILES = {
    "art-director":"Prüfe Bildhierarchie, Motivlesbarkeit und Komposition an einer konkreten Bildstelle.",
    "realism":"Prüfe sichtbare Licht-, Kontakt- und Materialwirkung. Kennzeichne nicht erkennbare Ursachen.",
    "detail":"Prüfe die örtliche Form, die Kanten und die Oberflächenstruktur am gefragten Detail.",
    "film-editor":"Prüfe die sichtbare Reihenfolge, Bildanschlüsse und Zustände beiderseits eines Schnitts.",
    "motion":"Prüfe Richtung, Lageänderung und sichtbare Bewegungsunterbrechung in der gezeigten Zeitfolge.",
    "verifier":"Überprüfe ausschließlich den konkret benannten Befund anhand der sichtbaren Belegstelle. "
               "Melde UNKLAR, wenn die Belegstelle das Urteil nicht trägt.",
}


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


class RenderSet:
    def __init__(self, model):
        self.model_sha256 = digest(model)
        self.reports = {}

    def verify(self, image, view, checksum):
        # A frame and a still use the report written by their respective renderer.
        frames = image.name.startswith("frame-")
        path = image.parent / ("frames.json" if frames else "ansichten.json")
        if path not in self.reports:
            if not path.is_file():
                raise ValueError(f"{image}: Rendernachweis fehlt ({path.name}).")
            report = read(path)
            if report.get("source_sha256") != self.model_sha256:
                raise ValueError(f"{image}: Modelldatei stimmt nicht mit dem Auftrag überein.")
            records = report["bildbelege" if frames else "views"]
            index = {r.get("file"): r for r in records}
            if len(index) != len(records):
                raise ValueError(f"{image}: Mehrdeutiger Rendernachweis in {path.name}.")
            self.reports[path] = index
        record = self.reports[path].get(image.name)
        if record is None or record.get("sha256") != checksum or view.get("sha256", checksum) != checksum:
            raise ValueError(f"{image}: Bildprüfsumme stimmt nicht mit dem Rendernachweis überein.")
        if (record.get("source_sha256") != self.model_sha256
                or view.get("source_sha256", self.model_sha256) != self.model_sha256):
            raise ValueError(f"{image}: Einzelbild gehört zu einer anderen Modellfassung.")
        active = record.get("active_parts")
        if not isinstance(active, list) or not all(isinstance(p, str) for p in active):
            raise ValueError(f"{image}: Aktivierte Modellteile wurden beim Rendern nicht erfasst.")
        for field in ("required_parts", "excluded_parts"):
            names = view.get(field, [])
            if not isinstance(names, list) or not all(isinstance(p, str) and p for p in names):
                raise ValueError(f"{image}: {field} muss eine Liste von Objektnamen sein.")
        missing = set(view.get("required_parts", [])) - set(active)
        unwanted = set(view.get("excluded_parts", [])) & set(active)
        if missing or unwanted:
            raise ValueError(f"{image}: Fehlende Modellteile {sorted(missing)}, "
                             f"unzulässig aktiviert {sorted(unwanted)}.")
        return record


def verified_set(root, model, views, dest, sheet_name=None):
    if not views or len({v["name"] for v in views}) != len(views):
        raise ValueError("Mindestens eine Ansicht und eindeutige Ansichtsnamen angeben.")
    proof = RenderSet(model)
    rows = []
    if sheet_name:
        columns = min(len(views), 4)
        sheet = Image.new("RGB", (columns * 300, math.ceil(len(views) / columns) * 328), "#181818")
    for i, view in enumerate(views):
        image = root / view["render"]
        raw = image.read_bytes()
        record = proof.verify(image, view, hashlib.sha256(raw).hexdigest())
        render_path = view["render"] if root == dest else str(image.resolve())
        rows.append({**view, **record, "render": render_path})
        if sheet_name:
            x, y = i % columns * 300, i // columns * 328
            with Image.open(io.BytesIO(raw)) as src:
                tile = ImageOps.contain(src.convert("RGB"), (300, 300))
                sheet.paste(tile, (x + (300 - tile.width) // 2, y + (300 - tile.height) // 2))
            ImageDraw.Draw(sheet).text((x+8, y+303), view["name"], fill="white", font_size=18)
    if sheet_name:
        sheet.save(dest / sheet_name, quality=90)
    save(dest / "pruefsatz.json", dict(model=str(model.resolve()), source_sha256=proof.model_sha256,
                                       views=rows))


def visible_rgb(image):
    """Composite hidden or partially visible pixels onto the same neutral background."""
    rgba = ImageOps.exif_transpose(image).convert("RGBA")
    canvas = Image.new("RGB", rgba.size, (128, 128, 128))
    canvas.paste(rgba.convert("RGB"), mask=rgba.getchannel("A"))
    return canvas


def packets(manifest, output, *, panel=False):
    config = read(manifest)
    sources = config["candidates"]
    reviewers = config.get("reviewers", (["film-editor","motion"] if "filmframes" in config
                                          else ["art-director","realism"]) if panel else [])
    criteria = config["criteria"]
    if len(set(reviewers)) != len(reviewers) or len(reviewers) < 2:
        raise ValueError("Mindestens zwei verschiedene Prüfer angeben.")
    if len(sources) < (1 if panel else 2):
        raise ValueError("Kandidaten fehlen." if panel else "Mindestens zwei Kandidaten angeben.")
    if set(sources) & {"reference", "gleichwertig", "unentscheidbar"}:
        raise ValueError("Reservierter Kandidatenname.")
    if not criteria or len(set(criteria)) != len(criteria):
        raise ValueError("Eindeutige Kriterien angeben.")
    root = Path(manifest).resolve().parent
    settings = config.get("panelregeln", {}) if panel else {}
    if set(settings) - set(criteria):
        raise ValueError("Panelregel ohne zugehöriges Kriterium.")
    for name, rule in settings.items():
        if set(rule) - {"minimum", "region", "region_vorlage", "schweregrad", "filmgrenzen", "filmwertung"}:
            raise ValueError("Unbekannte Panelregel: " + name)
        if "filmwertung" in rule and (rule["filmwertung"] != "messung" or not rule.get("filmgrenzen")):
            raise ValueError("Eine reine Filmwertung 'messung' benötigt ausdrücklich festgelegte Filmgrenzen.")
        for gate in rule.get("filmgrenzen", []):
            lo, hi = gate["bereich"]
            if (gate["frame"] not in config.get("filmframes",[]) or gate["merkmal"] not in ("grauwert","rgb_aenderung")
                    or not math.isfinite(lo) or not math.isfinite(hi) or not 0 <= lo <= hi <= 255):
                raise ValueError("Filmgrenze benötigt einen gewählten Frame und einen Bereich von 0 bis 255.")
        if rule.get("schweregrad", "erheblich") not in ("gering", "erheblich", "kritisch"):
            raise ValueError("Unbekannter Schweregrad in der Prüfregel: " + name)
        minimum = rule.get("minimum", 3)
        if type(minimum) is not int or not 1 <= minimum <= 3:
            raise ValueError("Der Mindestwert muss 1, 2 oder 3 sein.")
    inputs = {}
    secret = {"criteria": criteria, "reviewers": {}, "quellen": {}}
    film = "filmframes" in config
    if film:
        if any("region" in rule or "region_vorlage" in rule for rule in settings.values()):
            raise ValueError("Im Filmpanel den gemeinsamen Ausschnitt filmregion je Einzelbild angeben.")
        secret["filmproben"] = {}
    if panel:
        secret["panelregeln"] = settings
        profiles = config.get("rollenprofile", {})
        if set(profiles)-set(reviewers) or any(v not in PROFILES for v in profiles.values()):
            raise ValueError("Unbekanntes Rollenprofil oder Rollenname außerhalb der Prüfrunde.")
        secret["rollenprofile"] = {role:profiles.get(role,role if role in PROFILES else None)
                                  for role in reviewers}
    for key, name in {"reference": config["reference"], **sources}.items():
        path = (root / name).resolve(strict=True)
        if film:
            from filmstreifen import filmstreifen

            inputs[key], markers = filmstreifen(path, config["filmframes"], config.get("filmregion", [0,0,1,1]))
            secret["filmproben"][key] = dict(zeitmarken=markers, region=config.get("filmregion", [0,0,1,1]))
            fingerprint = digest(path)
        else:
            raw = path.read_bytes()
            with Image.open(io.BytesIO(raw)) as image:
                inputs[key] = visible_rgb(image)
            fingerprint = hashlib.sha256(raw).hexdigest()
        secret["quellen"][key] = {"datei": str(path), "sha256": fingerprint}
    dest = new_path(output)
    dest.mkdir()
    for index, reviewer in enumerate(reviewers, 1):
        folder = dest / f"P{index:02d}"
        folder.mkdir()
        codes = {}
        items = list(sources.items())
        random.SystemRandom().shuffle(items)
        for candidate, source in [("reference", config["reference"]), *items]:
            code = "Vorlage" if candidate == "reference" else secrets.token_hex(3)
            while code in codes:
                code = secrets.token_hex(3)
            inputs[candidate].save(folder / (code + ".png"))
            if candidate != "reference":
                codes[code] = candidate
        record = {"reviewer": reviewer, "observations": [
            {"criterion": criterion, "preferred": None, "severity": None, "blocks_preferred": False, "evidence": ""}
            for criterion in criteria]}
        save(folder / "urteil.json", record)
        secret["reviewers"][folder.name] = {"reviewer": reviewer, "codes": codes,
            "sha256": {p.name:digest(p) for p in folder.glob("*.png")}}
    save(dest / "zuordnung-privat.json", secret)


def resolve(folder, output):
    folder = Path(folder)
    rules = read(folder / "zuordnung-privat.json")
    grouped = defaultdict(list)
    for packet, entry in rules["reviewers"].items():
        for file, expected in entry["sha256"].items():
            if digest(folder/packet/file) != expected:
                raise ValueError("Prüfbild seit der Ausgabe verändert: " + packet)
        verdict = read(folder / packet / "urteil.json")
        items = verdict["observations"]
        if verdict["reviewer"] != entry["reviewer"] or sorted(x["criterion"] for x in items) != sorted(rules["criteria"]):
            raise ValueError("Prüfer oder Kriteriensatz passt nicht: " + packet)
        for item in items:
            choice, severity = item["preferred"], item["severity"]
            if not item["evidence"].strip() or severity not in ("gering", "erheblich", "kritisch"):
                raise ValueError("Beleg und Schweregrad fehlen: " + packet)
            if choice in ("gleichwertig", "unentscheidbar"):
                candidate = choice
            else:
                candidate = entry["codes"][choice]
            record = dict(reviewer=entry["reviewer"], preferred=candidate,
                severity=severity, blocks_preferred=item.get("blocks_preferred",False), evidence=item["evidence"])
            if "panelregeln" in rules:
                scores = item["einzelbewertungen"]
                if sorted(row["code"] for row in scores) != sorted(entry["codes"]):
                    raise ValueError("Fehlende oder zusätzliche Einzelbewertung: " + packet)
                if any((row["wert"] is not None and (type(row["wert"]) is not int or not 0 <= row["wert"] <= 3))
                       or not row["beleg"].strip() for row in scores):
                    raise ValueError("Ungültige Einzelbewertung: " + packet)
                record["bewertungen"] = {entry["codes"][row["code"]]: {"wert":row["wert"], "beleg":row["beleg"]}
                                         for row in scores}
                record["referenzbeschreibung"] = item["referenzbeschreibung"]
            grouped[item["criterion"]].append(record)
    results = []
    for criterion, items in grouped.items():
        choices = {item["preferred"] for item in items}
        state = "Konsens" if len(choices) == 1 and "unentscheidbar" not in choices else "Nachprüfung"
        results.append(dict(criterion=criterion, state=state, observations=items))
    stop = any(any(i["blocks_preferred"] for i in r["observations"]) or
        (r["state"] == "Nachprüfung" and any(i["severity"] in ("erheblich","kritisch") for i in r["observations"]))
        for r in results)
    report = {"criteria": results, "stop": stop}
    if "filmproben" in rules:
        report["filmproben"] = rules["filmproben"]
    if "rollenprofile" in rules:
        report["rollenprofile"] = rules["rollenprofile"]
    if "quellen" in rules:
        report["quellen"] = rules["quellen"]
    if "panelregeln" in rules:
        candidates = {}
        for candidate in next(iter(rules["reviewers"].values()))["codes"].values():
            verdicts = {}
            for name, observations in grouped.items():
                minimum = rules["panelregeln"].get(name, {}).get("minimum", 3)
                values = [row["bewertungen"][candidate]["wert"] for row in observations]
                if all(v is not None and v >= minimum for v in values):
                    status = "erfüllt"
                elif all(v is not None and v < minimum for v in values):
                    status = "verfehlt"
                else:
                    status = "Nachprüfung"
                verdicts[name] = dict(status=status, minimum=minimum, werte=values)
            states = {v["status"] for v in verdicts.values()}
            status = "verfehlt" if "verfehlt" in states else "Nachprüfung" if "Nachprüfung" in states else "erfüllt"
            candidates[candidate] = dict(status=status, kriterien=verdicts)
        report["kandidaten"] = candidates
        report["panelregeln"] = rules["panelregeln"]
        report["stop"] |= not any(row["status"] == "erfüllt" for row in candidates.values())
    save(new_path(output), report)


def scan(folder, output, cuts):
    files = sorted(p for p in Path(folder).iterdir() if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".tif", ".bmp"))
    if len(files) < 2:
        raise ValueError("Mindestens zwei lexikalisch geordnete Bilder erforderlich.")
    cuts = set(cuts)
    if not cuts.issubset(p.name for p in files[1:]):
        raise ValueError("Ein deklarierter Schnitt liegt außerhalb der Bildfolge.")
    previous, previous_edges, results = None, None, []
    for file in files:
        with Image.open(file) as img:
            a = np.asarray(img.convert("L").resize((128, 128)), dtype=float) / 255
        flags = []
        mean = float(a.mean())
        edges = float(np.abs(np.diff(a,axis=0)).mean() + np.abs(np.diff(a,axis=1)).mean())
        delta = None if previous is None else float(np.abs(a - previous).mean())
        if float(np.quantile(a, .99)) < .04:
            flags.append("nahezu schwarz")
        if float(np.quantile(a, .01)) > .96:
            flags.append("nahezu weiß")
        if previous is not None and file.name not in cuts:
            if delta < .001:
                flags.append("unveränderte Bildprobe" if delta == 0 else "nahezu unveränderte Bildprobe")
            if abs(mean - float(previous.mean())) > .20:
                flags.append("Helligkeitssprung")
            if delta > .22:
                flags.append("möglicher Schnitt oder Bewegungssprung")
            if previous_edges - edges > .01 and 0 < edges < previous_edges*.35:
                flags.append("starker Verlust sichtbarer Kanten")
        results.append(dict(frame=file.name, mean=round(mean, 5), mean_edge=round(edges,5), mean_absolute_delta=delta,
                            declared_cut=file.name in cuts, candidates=flags))
        previous, previous_edges = a, edges
    save(new_path(output), results)


def views(manifest, output):
    config = read(manifest)
    root = Path(manifest).resolve().parent
    proof = RenderSet(root / config["model"]) if "model" in config else None
    required = config["required"]
    entries = config["views"]
    names = [entry["name"] for entry in entries]
    if not required or len(set(names)) != len(names) or len(set(required)) != len(required):
        raise ValueError("Leere oder doppelte Ansichten.")
    rows = []
    for entry in entries:
        row = dict(name=entry["name"], state="Sichtvergleich", observations=entry["observations"])
        for key in ("photo","render"):
            p = (root/entry[key]).resolve(strict=True)
            with Image.open(p) as img:
                row[key] = dict(file=p.name, size=list(ImageOps.exif_transpose(img).size), sha256=digest(p))
        if proof:
            row["rendernachweis"] = proof.verify(root / entry["render"], entry, row["render"]["sha256"])
        elif "required_parts" in entry or "excluded_parts" in entry:
            raise ValueError(f"{entry['render']}: Für die Variantenprüfung fehlt model im Register.")
        if row["photo"]["sha256"] == row["render"]["sha256"]:
            raise ValueError("Vorlage und Renderbild identisch.")
        if "camera" in entry:
            camera = read(root/entry["camera"])
            if camera["quelle_foto"] != row["photo"]["file"] or camera["bildgroesse"] != row["photo"]["size"]:
                raise ValueError("Kamera gehört nicht zu dieser Fotodatei.")
            binding = {}
            for key, field in (("photo","foto_sha256"), ("render","render_sha256")):
                if field in camera and camera[field] != row[key]["sha256"]:
                    raise ValueError(f"{key}: Prüfsumme der Kameraregistrierung passt nicht zur Datei.")
                binding[key] = "SHA-256 geprüft" if field in camera else "Altnachweis ohne Prüfsumme"
            row["kameranachweis"] = binding
            row["kamera_kontrollgrenze_bestanden"] = camera.get("abnahme", {}).get("bestanden")
            if row["render"]["size"] != camera["bildgroesse"]:
                raise ValueError("Kalibrierte Projektion und Renderbild haben unterschiedliche Abmessungen.")
            checks = [p for p in camera["points"] if p["role"] == "check"]
            if not checks:
                raise ValueError("Unabhängige Kontrollpunkte fehlen.")
            errors = [math.dist(p["projiziert_px"],p["px"]) for p in checks]
            if not all(math.isfinite(e) for e in errors):
                raise ValueError("Ungültiger Bildabstand.")
            rms = math.sqrt(sum(e*e for e in errors)/len(errors))
            limit = entry["maximum_rms_px"]
            if not math.isfinite(limit) or limit < 0:
                raise ValueError("RMS-Grenze muss endlich und nichtnegativ sein.")
            row.update(rms_px=rms,limit_px=limit,held_out=len(checks),worst=checks[errors.index(max(errors))]["name"],
                       max_px=max(errors), focal_at_search_limit=camera["brennweite_an_suchgrenze"],
                       state="innerhalb Pixelgrenze" if rms <= limit else "Pixelgrenze überschritten")
        rows.append(row)
    missing = [view for view in required if view not in names]
    selected = [row for row in rows if row["name"] in required]
    within_limit = not missing and all(row["state"] == "innerhalb Pixelgrenze" for row in selected)
    verified = not missing and all(row.get("kameranachweis") == {"photo":"SHA-256 geprüft", "render":"SHA-256 geprüft"}
                                   for row in selected)
    conflicts = config.get("conflicts", [])
    passed = within_limit and verified and not conflicts and all(
        row.get("kamera_kontrollgrenze_bestanden") is not False for row in selected)
    save(new_path(output), dict(views=rows, missing=missing, conflicts=conflicts,
         coverage_complete=not missing, all_required_within_pixel_limit=within_limit,
         all_required_camera_sources_verified=verified, verbindlich_bestanden=passed))
    return passed


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    demo = sub.add_parser("muster")
    demo.add_argument("output")
    orbit = sub.add_parser("rundblick")
    orbit.add_argument("blend")
    orbit.add_argument("collection")
    orbit.add_argument("output")
    orbit.add_argument("--anzahl", type=int, default=8)
    renders = sub.add_parser("rendersatz", help="Renderherkunft und Modellteile je Ansicht prüfen.")
    renders.add_argument("auftrag", type=Path)
    renders.add_argument("output")
    renders.add_argument("--tafel", action="store_true")
    for cmd in ("blind", "auswerten", "bildfolge", "ansichten", "modell"):
        parser = sub.add_parser(cmd)
        parser.add_argument("input")
        if cmd == "modell":
            parser.add_argument("recipe")
        parser.add_argument("output")
        if cmd == "bildfolge":
            parser.add_argument("--schnitt", action="append", default=[])
        if cmd == "ansichten":
            parser.add_argument("--verbindlich", action="store_true")
    a = cli.parse_args()
    if a.command == "blind":
        packets(a.input, a.output)
    elif a.command == "auswerten":
        resolve(a.input, a.output)
    elif a.command == "bildfolge":
        if Path(a.input).is_file():
            dest = new_path(a.output)
            with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
                subprocess.run([ffmpeg(),"-hide_banner","-v","error","-i",str(Path(a.input).resolve(strict=True)),
                                "-map","0:v:0","-an","-vf","scale=128:128","-fps_mode","passthrough",
                                str(Path(tmp)/"%08d.png")],check=True)
                scan(tmp,dest,a.schnitt)
        else:
            scan(a.input, a.output, a.schnitt)
    elif a.command == "ansichten":
        if not views(a.input, a.output) and a.verbindlich:
            raise SystemExit(2)
    elif a.command == "muster":
        dest = new_path(a.output)
        dest.mkdir()
        run_blender("abnahme_muster.py", [dest])
    elif a.command == "rundblick":
        dest = new_path(a.output)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / "rundblick"
            stage.mkdir()
            run_blender("abnahme_rundblick.py", [a.collection,stage,a.anzahl], a.blend)
            entries = [dict(name=f"{i*360/a.anzahl:g} Grad", render=f"ansicht-{i:02}.png")
                       for i in range(a.anzahl)]
            verified_set(stage, Path(a.blend), entries, stage, "Rundblick.jpg")
            stage.rename(dest)
    elif a.command == "rendersatz":
        plan = read(a.auftrag)
        dest = new_path(a.output)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            stage = Path(tmp) / "satz"
            stage.mkdir()
            verified_set(a.auftrag.parent, a.auftrag.parent / plan["model"], plan["views"], stage,
                         "Tafel.jpg" if a.tafel else None)
            stage.rename(dest)
    else:
        run_blender("abnahme_blender.py", [Path(a.recipe).resolve(strict=True), new_path(a.output)], a.input)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))
