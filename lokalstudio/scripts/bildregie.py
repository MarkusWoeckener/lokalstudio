"""Review a frame locally, compare it with targets or extract effects and shots from a reference film."""

from cli_help import ArgumentParser
from plan_fields import SEVERITIES, plan_fields
import json
import math
import re
from pathlib import Path
import subprocess
import tempfile
import numpy as np
from PIL import Image
from scipy import ndimage
from bildpruefer_setup import ROOT, MODEL, PROJECTOR
from filmpruefung import analyse
from image_region import fractional_extent
from studio import new_path
from abnahme import visible_rgb

ROLES = {
    "gestaltung": "Assess the composition in English. In at most two sentences, describe the main subject, its position and the effect of contrast.",
    "realismus": "Assess the lighting and materials in English. In two sentences, describe visible cues such as highlights, texture or contact with the ground. If you cannot identify a material from the image, say so.",
    "detail": "Inspect the fine detail. In two short English sentences, describe one visible detail, its location and what you cannot resolve.",
}


def model(image, prompt, runtime, limit=100, *, grammar=None):
    binaries = list((runtime / "llama").rglob("llama-mtmd-cli.exe"))
    if len(binaries) != 1 or not all((runtime / k).is_file() for k in (MODEL, PROJECTOR)):
        raise ValueError("Set up local image review with bildpruefer_setup.py.")
    cmd = [
        str(binaries[0]),
        "-m",
        str(runtime / MODEL),
        "--mmproj",
        str(runtime / PROJECTOR),
        "--image",
        str(image),
        "-p",
        prompt,
        "--temp",
        "0",
        "--seed",
        "42",
        "-t",
        "4",
        "-c",
        "4096",
        "--no-warmup",
        "-n",
        str(limit),
    ]
    if grammar:
        cmd.extend(["--grammar", grammar])
    res = subprocess.run(cmd, capture_output=True, encoding="utf8", errors="replace", timeout=360)
    if res.returncode or not res.stdout.strip():
        raise RuntimeError(res.stderr[-1600:])
    answer = res.stdout.strip()
    if not answer.endswith((".", "!", "?")):
        last = max(answer.rfind(ch) for ch in (".", "!", "?"))
        if last > 15:
            answer = answer[: last + 1]
    return answer


def crop(image, roi):
    return image.crop(fractional_extent(image.size, roi))


def metrics(im):
    # Evaluate candidates at a common spatial resolution.
    rgb = np.asarray(im.convert("RGB").resize((160, 120), Image.Resampling.LANCZOS), dtype=float) / 255
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722])
    gradients = np.hypot(ndimage.sobel(lum, axis=0), ndimage.sobel(lum, axis=1)) / 8
    return dict(
        helligkeit=float(lum.mean()),
        kontrast=float(lum.std()),
        kanten=float(gradients.mean()),
        hell_clipping=float((lum > 0.98).mean()),
        dunkel_clipping=float((lum < 0.02).mean()),
        waerme=float((rgb[:, :, 0] - rgb[:, :, 2]).mean()),
    )


def review(a, dest):
    with Image.open(a.bild) as source:
        img = visible_rgb(source)
    if a.region:
        img = crop(img, a.region)
    img.thumbnail((720, 720))
    image = dest / "pruefbild.png"
    img.save(image)
    reviews = {}
    # Separate model processes isolate each role's image context and conclusion.
    for role, prompt in ROLES.items():
        reviews[role] = model(image, prompt, a.laufzeit)
    return dict(
        bild=str(a.bild),
        region=a.region,
        modell=MODEL,
        rollen=reviews,
        messwerte=metrics(img),
        aussage="The model reviewed the image without a reference photograph. Attributions and material identifications are tentative.",
    )


def validate(goals):
    if not goals:
        raise ValueError("Provide at least one measurable image target or a semantic question.")
    for g in goals:
        if not math.isfinite(g.get("gewicht", 1)) or g.get("gewicht", 1) <= 0:
            raise ValueError("Target weight must be positive.")
        if "frage" in g:
            if not g["frage"].strip():
                raise ValueError("The target question is empty.")
        else:
            if not all(math.isfinite(g[k]) for k in ("min", "max")) or g["min"] > g["max"]:
                raise ValueError("Invalid target range.")


def filmwerte(rule, measures):
    details = []
    for gate in rule.get("filmgrenzen", []):
        marker = next(m for m in measures if m["frame"] == gate["frame"])
        metric = {"grauwert": "grayscale", "rgb_aenderung": "rgb_change"}[gate["merkmal"]]
        value = marker[metric]
        label = {"grayscale": "gray level", "rgb_change": "RGB change"}[metric]
        lo, hi = gate["bereich"]
        details.append((value is not None and lo <= value <= hi,
                        f"Frame {gate['frame']}, {label}: {value}, required range [{lo}, {hi}]"))
    return details


def panel(a, dest):
    from abnahme import MAPPING, digest, packets, resolve, PROFILES

    config = plan_fields(json.loads(a.plan.read_text("utf-8-sig")), 'panel')
    packets(a.plan, dest / "round", panel=True)
    directory = dest / "round"
    mapping_file = directory / MAPPING
    mapping = plan_fields(json.loads(mapping_file.read_text("utf8")), "panel_report", english=True)
    for packet in sorted(directory.glob("P[0-9]*")):
        hashes = mapping["reviewers"][packet.name]["sha256"]
        form = packet / "verdict.json"
        data = json.loads(form.read_text("utf8"))
        files = [packet / "reference.png", *sorted(f for f in packet.glob("*.png") if f.stem != "reference")]
        for index, obs in enumerate(data["observations"], 1):
            criterion = obs["criterion"]
            role = data["reviewer"]
            rule = config.get("panelregeln", {}).get(criterion, {})
            measure_only = rule.get("filmwertung") == "messung"
            sequence = (
                "The sheet shows frames in chronological order, from left to right across each row. "
                "Refer to visible differences between specific frames and to their order. "
                if "filmframes" in config else ""
            )
            lens = PROFILES.get(mapping["role_profiles"][role], "")
            context = sequence + lens + " "
            roi = rule.get("region", [0, 0, 1, 1])
            with Image.open(files[0]) as source:
                ref_crop = crop(source, rule.get("region_vorlage", roi))
                ref_crop.thumbnail((720, 720))
                ref_image = packet / f"criterion-{index}-reference.png"
                ref_crop.save(ref_image)
                hashes[ref_image.name] = digest(ref_image)
            if measure_only:
                checks = filmwerte(rule, mapping["film_samples"]["reference"]["timestamps"])
                if not all(ok for ok,_ in checks):
                    raise ValueError("The reference film falls outside the specified measurement limits: " + criterion)
                ref = "Pixel measurement · " + " / ".join(text for _,text in checks)
            else:
                ref = model(
                    ref_image,
                    context + f"As {role}, describe the visible feature relevant to “{criterion}” in one short English sentence.",
                    a.laufzeit,
                    90,
                )
            rated = []
            for candidate in files[1:]:
                with Image.open(candidate) as src:
                    region = crop(src, roi)
                    stat = metrics(region)
                    region.thumbnail((720, 720))
                    sample = packet / f"criterion-{index}-{candidate.stem}.png"
                    region.save(sample)
                    hashes[sample.name] = digest(sample)
                hint = f"Brightness standard deviation in the crop: {stat['kontrast']:.3f} on a scale from 0 to 1. "
                if sequence:
                    key = mapping["reviewers"][packet.name]["codes"][candidate.stem]
                    measures = mapping["film_samples"][key]["timestamps"]
                    checks = filmwerte(rule, measures)
                    if measure_only:
                        rated.append(dict(code=candidate.stem, score=3 if all(ok for ok,_ in checks) else 0,
                                          evidence="Pixel measurement · " + " / ".join(text for _,text in checks)))
                        continue
                    hint += "Measured mean gray level per frame (0 is black, 255 is white): " + ", ".join(
                        f"#{r['frame']}={r['grayscale']}" for r in measures) + ". "
                    if all(r["rgb_change"] == 0 for r in measures[1:]):
                        hint += "All frame crops shown have identical pixels. "
                if stat["kontrast"] < 0.001:
                    hint += "The candidate image is uniform and shows no object outlines. "
                prompt = (
                    context + f"As {role}, rate only the candidate image shown. Criterion: {criterion}. "
                    f"The separate reference description is: {ref} "
                    + hint
                    + "How clearly does the candidate show the reference feature? Start with 0 (absent), 1 (weak), "
                    "2 (partial), 3 (clear) or UNCLEAR. If the criterion requires recognizable objects, "
                    "score an image with no visible objects 0. If the image cannot answer the question, "
                    "choose UNCLEAR. Give one visible reason in a short English sentence."
                )
                answer = model(sample, prompt, a.laufzeit, 90,
                               grammar=r'root ::= ("0" | "1" | "2" | "3" | "UNCLEAR") ": " [^\r\n]+')
                value = re.match(r"^\s*\**(?:Rating\s*:?\s*)?([0-3])\b", answer, re.I)
                score = int(value[1]) if value else None
                findings = [text for ok,text in checks if not ok] if sequence else []
                if findings:
                    score = 0
                    answer += " · Outside measurement limits: " + " / ".join(findings)
                rated.append(dict(code=candidate.stem, score=score, evidence=answer))
            preferred = "undecidable"
            if all(row["score"] is not None for row in rated):
                best = max(row["score"] for row in rated)
                winners = [row["code"] for row in rated if row["score"] == best]
                if best > 0:
                    preferred = winners[0] if len(winners) == 1 else "equivalent"
            obs.update(
                preferred=preferred,
                severity=SEVERITIES[rule.get("schweregrad", "erheblich")],
                evidence=" | ".join(f"{row['code']}: {row['evidence']}" for row in rated),
                blocks_preferred=False,
                reference_description=ref,
                ratings=rated,
            )
        write(form, data)
    write(mapping_file, mapping)
    resolve(directory, dest / "evaluation.json")
    report = json.loads((dest / "evaluation.json").read_text("utf8"))
    if any(o["preferred"] == "undecidable" for row in report["criteria"] for o in row["observations"]):
        report["stop"] = True
    numeric = [k for k, rule in config.get("panelregeln", {}).items() if rule.get("filmwertung") == "messung"]
    only_numeric = set(numeric) == set(config["criteria"])
    return dict(model=None if only_numeric else MODEL,
                source="pixel_measurement" if only_numeric else "Separate runs of the same local vision model",
                measurement_only_criteria=numeric, **report)


def choose(a, dest):
    cfg = plan_fields(json.loads(a.plan.read_text("utf-8-sig")), "goals")
    goals = cfg["ziele"]
    validate(goals)
    if len(a.bilder) < 2:
        raise ValueError("Provide at least two designs.")
    results = []
    for i, path in enumerate(a.bilder):
        with Image.open(path) as src:
            im = visible_rgb(src)
        details = []
        for j, g in enumerate(goals):
            region = crop(im, g.get("region", [0, 0, 1, 1]))
            if "frage" in g:
                region.thumbnail((720, 720))
                sample = dest / f"probe-{i + 1}-{j + 1}.png"
                region.save(sample)
                evidence = model(
                    sample,
                    "Answer Yes or No first, then give a short reason in English based on what you can see. " + g["frage"],
                    a.laufzeit,
                    70,
                )
                first = evidence.lower().strip().split()[0].strip(".,:;!*")
                success = {"yes": True, "no": False}.get(first)
                value = None
            else:
                value = metrics(region)[g["merkmal"]]
                success = g["min"] <= value <= g["max"]
                evidence = f"{g['merkmal']} in [{g['min']}, {g['max']}]"
            details.append(
                dict(
                    ziel=g.get("name", g.get("frage", g.get("merkmal"))),
                    erfuellt=success,
                    beleg=evidence,
                    wert=value,
                )
            )
        weight = sum(g.get("gewicht", 1) for g in goals)
        score = sum(g.get("gewicht", 1) for g, d in zip(goals, details) if d["erfuellt"] is True) / weight
        unknown = sum(g.get("gewicht", 1) for g, d in zip(goals, details) if d["erfuellt"] is None) / weight
        results.append(
            dict(datei=str(path), erfuellung=score, moegliche_erfuellung=score + unknown, ziele=details)
        )
    best = max(r["erfuellung"] for r in results)
    winners = [r["datei"] for r in results if r["moegliche_erfuellung"] >= best]
    return dict(
        entwuerfe=results, auswahl=winners if best > 0 else [], eindeutig=best > 0 and len(winners) == 1
    )


def reference_shots(a, dest):
    report, frames = analyse(a.film, a.schnittschwelle, dest)
    # Always keep provenance and ambiguity in the editorial plan. A 2-D drift alone
    # cannot tell a camera move from an object move.
    fps = report["fps"]
    if not fps:
        raise ValueError("Missing frame rate.")
    if a.basis:
        basis = json.loads(a.basis.read_text("utf-8-sig"))
    else:
        basis = dict(camera="Film camera", position=[0, -4, 1.5], target=[0, 0, 1], lens=40, focus=4, ev=0)
    # A flash can trigger two adjacent cut candidates. Verify that the images
    # before and after it actually agree before assigning it to the same shot.
    cuts = set(report["schnitte_s"])
    for frame in frames[1:]:
        motion = frame.get("verschiebung_vor_schnittpruefung", frame["verschiebung"])
        if motion and frame["histogrammabstand"] < 0.08:
            cuts.discard(frame["zeit_s"])
        if not motion and frame["histogrammabstand"] > 0.60 and frame["mittlere_grauaenderung"] > 25:
            cuts.add(frame["zeit_s"])
    for j in range(1, len(frames) - 1):
        before, now, after = frames[j - 1 : j + 2]
        if now["helligkeit"] - max(before["helligkeit"], after["helligkeit"]) > 25 and (
            after["differenz_zum_vorvorbild"] < 12 or after["histogrammabstand_vorvorbild"] < 0.06
        ):
            cuts.discard(now["zeit_s"])
            cuts.discard(after["zeit_s"])
    bounds = [0, *sorted(cuts), report["dauer_s"]]
    shots = []
    evidence = []
    for i, (start, end) in enumerate(zip(bounds, bounds[1:])):
        group = [f for f in frames if start <= f["zeit_s"] < end]
        if not group:
            continue
        times = np.array([f["zeit_s"] for f in group])
        light = np.array([f["helligkeit"] for f in group])
        effects = []
        keys = {0, len(group) - 1}
        evs = np.zeros(len(group))
        for j in range(1, len(group) - 1):
            diff = light[j] - (light[j - 1] + light[j + 1]) / 2
            if diff > 32 and light[j] - max(light[j - 1], light[j + 1]) > 25:
                effects.append(dict(art="Brightness spike", sekunde=float(times[j]), messung=float(diff)))
                keys.update([j - 1, j, j + 1])
                evs[j] = min(3, math.log2(max(1, light[j]) / max(1, (light[j - 1] + light[j + 1]) / 2)))
        l = light[-1] - light[0]
        if len(group) >= 4 and abs(l) > 28 and (np.diff(light) * np.sign(l) >= -3).mean() > 0.8:
            effects.append(dict(art="Brightening" if l > 0 else "Darkening", messung=float(l)))
            evs += np.linspace(
                0, np.clip(math.log2(max(1, light[-1]) / max(1, light[0])), -3, 3), len(group)
            )
        vectors = [f["verschiebung"] for f in group[1:] if f["verschiebung"]]
        shift = np.zeros(2)
        if vectors:
            v = np.array([[r["dx"], r["dy"]] for r in vectors], dtype=float)
            mean = np.median(v, axis=0)
            if (
                np.linalg.norm(mean) >= 1
                and len(v) >= 0.5 * max(1, len(group) - 1)
                and np.mean(v @ mean > 0) > 0.7
            ):
                shift = mean * len(v)
                effects.append(
                    dict(
                        art="Directional image motion",
                        dx_px=float(shift[0]),
                        dy_px=float(shift[1]),
                        raster=[160, 90],
                    )
                )
        # First source frame is Blender frame 1. Use actual PTS for variable frame rates.
        startframe = round(start * fps) + 1
        lastframe = max(startframe, round(end * fps))
        pos = np.array(basis["position"], dtype=float)
        target = np.array(basis["target"], dtype=float)
        view = target - pos
        dist = np.linalg.norm(view)
        if not dist or basis["lens"] <= 0:
            raise ValueError("Invalid base camera.")
        forward = view / dist
        right = np.cross(forward, [0, 0, 1])
        if np.linalg.norm(right) < 1e-8:
            right = np.cross(forward, [0, 1, 0])
        right /= np.linalg.norm(right)
        up = np.cross(right, forward)
        slide = dist * 36 / basis["lens"] * (-right * shift[0] + up * shift[1]) / 160
        keyed = {}
        for j in sorted(keys):
            f = min(lastframe, max(startframe, round(times[j] * fps) + 1))
            portion = j / max(1, len(group) - 1)
            keyed[f] = dict(
                frame=f,
                position=(pos + slide * portion).tolist(),
                target=(target + slide * portion).tolist(),
                lens=basis["lens"],
                focus=basis["focus"],
                ev=basis["ev"] + float(evs[j]),
            )
        shots.append(
            dict(
                name=f"Shot {i + 1}",
                start=startframe,
                camera=basis["camera"],
                keys=list(keyed.values()),
            )
        )
        notes = [
            n
            for seg in report["einstellungsanalyse"]
            if start <= seg["von_s"] < end
            for n in seg["pruefhinweise"]
        ]
        entry = dict(zeit_s=[start, end], effekte=effects, hinweise=notes)
        if a.bildanalyse:
            from studio import ffmpeg

            still = dest / f"einstellung-{i + 1}.png"
            subprocess.run(
                [
                    ffmpeg(),
                    "-nostdin",
                    "-v",
                    "error",
                    "-ss",
                    str(group[len(group) // 2]["zeit_s"]),
                    "-i",
                    str(a.film),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=640:-2",
                    str(still),
                ],
                check=True,
            )
            prompt = f"For the goal “{a.zielwirkung}”, which lighting or composition feature in this frame should the shot list retain? Briefly describe one visible feature in English."
            entry["sichtbefund"] = model(still, prompt, a.laufzeit)
            shots[-1]["gestaltung"] = entry["sichtbefund"]
        shots[-1]["beobachtete_effekte"] = effects
        evidence.append(entry)
    write(dest / "shots.json", dict(fps=fps, shots=shots))
    return dict(
        quelle=str(a.film),
        fps=fps,
        einstellungen=evidence,
        kamerawerte="The draft uses the base camera. Image displacement is interpreted as a possible tracking shot.",
    )


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), "utf8")


def main():
    p = ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("critique", aliases=["einzelkritik"])
    c.set_defaults(cmd="einzelkritik")
    c.add_argument("bild", metavar="image", type=Path)
    c.add_argument("ausgabe", metavar="output")
    c.add_argument("--region", nargs=4, type=float, metavar=("X", "Y", "WIDTH", "HEIGHT"),
                   help="Fractions of image size from the top left. Right and bottom edges are exclusive.")
    e = sub.add_parser("design", aliases=["entwurf"])
    e.set_defaults(cmd="entwurf")
    e.add_argument("plan", type=Path)
    e.add_argument("ausgabe", metavar="output")
    e.add_argument("bilder", metavar="images", nargs="+", type=Path)
    v = sub.add_parser("panel")
    v.add_argument("plan", type=Path)
    v.add_argument("ausgabe", metavar="output")
    v.add_argument("--binding", "--verbindlich", dest="verbindlich", action="store_true", help="Exit with status 2 if further review is needed or no candidate qualifies.")
    for cli in (c, e, v):
        cli.add_argument("--runtime", "--laufzeit", dest="laufzeit", type=Path, default=ROOT)
    f = sub.add_parser("reference-direction", aliases=["referenzregie"])
    f.set_defaults(cmd="referenzregie")
    f.add_argument("film", type=Path)
    f.add_argument("ausgabe", metavar="output")
    f.add_argument("--base", "--basis", dest="basis", type=Path)
    f.add_argument("--cut-threshold", "--schnittschwelle", dest="schnittschwelle", type=float, default=8)
    f.add_argument("--image-analysis", "--bildanalyse", dest="bildanalyse", action="store_true")
    f.add_argument("--runtime", "--laufzeit", dest="laufzeit", type=Path, default=ROOT)
    f.add_argument("--target-effect", "--zielwirkung", dest="zielwirkung", default="Make the subject and the lighting clear")
    a = p.parse_args()
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "regie"
        dest.mkdir()
        data = {
            "einzelkritik": review,
            "entwurf": choose,
            "referenzregie": reference_shots,
            "panel": panel,
        }[a.cmd](a, dest)
        write(dest / "findings.json", data)
        dest.rename(target)
    if a.cmd == "panel" and a.verbindlich and data["stop"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
