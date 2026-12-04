"""Plan shots locally, render variants, measure motion in reference footage and master audio."""
from cli_help import ArgumentParser
from plan_fields import plan_fields
import csv
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from studio import ffmpeg, new_path, run_blender


TEMPLATES = Path(__file__).resolve().parent.parent / "templates" / "film"


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")


def plan(args, staging):
    shutil.copytree(TEMPLATES, staging, dirs_exist_ok=True)
    path = staging / "filmplan.json"
    if args.briefing:
        film = plan_fields(json.loads(args.briefing.read_text(encoding="utf-8-sig")), 'film')
        if not film["titel"].strip() or not film["gestaltung"]["ziel"].strip() or not film["einstellungen"]:
            raise ValueError("A brief needs a title, a visual goal and shots.")
        fps = float(film["fps"])
        if not 0.01 <= fps <= 240:
            raise ValueError("Specify a frame rate between 0.01 and 240.")
        elapsed, previous, names = 0.0, 0, set()
        for index, shot in enumerate(film["einstellungen"], 1):
            for field in ("id", "kamera", "motiv"):
                if not shot[field].strip():
                    raise ValueError("Empty field in shot " + str(index) + ": " + field)
            if shot["id"] in names:
                raise ValueError("Duplicate shot ID: " + shot["id"])
            names.add(shot["id"])
            duration = float(shot["dauer_s"])
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError("Invalid duration: " + shot["id"])
            elapsed += duration
            boundary = math.floor(elapsed * fps + 0.5)
            count = boundary - previous
            first = shot.get("quellstart", previous + 1)
            if count < 1 or type(first) is not int or first < 0:
                raise ValueError("Shot has no valid source frame range: " + shot["id"])
            shot.setdefault("sensor_horizontal_mm", 36)
            if not all(math.isfinite(float(shot[k])) and float(shot[k]) > 0
                       for k in ("brennweite_mm", "sensor_horizontal_mm")):
                raise ValueError("Check focal length and sensor width: " + shot["id"])
            shot.setdefault("bewegung", "")
            shot.setdefault("anschluss", "")
            shot.update(start=first, end=first + count - 1, frames=f"bilder-{index:03d}")
            previous = boundary
        if "dauer_s" in film:
            goal = float(film["dauer_s"])
            if not math.isfinite(goal) or goal <= 0 or math.floor(goal * fps + 0.5) != previous:
                raise ValueError("Target duration and total shot durations give different frame counts.")
        # Preserve media paths when the briefing and generated plan live in different folders.
        for cue in film.get("audio", []):
            cue["file"] = str((args.briefing.parent / cue["file"]).resolve())
        for shot in film["einstellungen"]:
            if shot.get("grade", {}).get("lut"):
                shot["grade"]["lut"] = str((args.briefing.parent / shot["grade"]["lut"]).resolve())
        save_json(path, plan_fields(film, "film", english=True))
        return
    film = plan_fields(json.loads(path.read_text(encoding="utf-8")), 'film')
    film["titel"] = args.titel
    save_json(path, plan_fields(film, "film", english=True))


def cut_plan(args, staging):
    path = args.plan.resolve(strict=True)
    film = plan_fields(json.loads(path.read_text(encoding="utf-8-sig")), 'film')
    fps = float(film["fps"])
    if not 0 < fps <= 240:
        raise ValueError("Invalid frame rate")
    shots, timeline, names = [], [], set()
    frame = 0
    for shot in film["einstellungen"]:
        label, first, last = shot["id"], shot["start"], shot["end"]
        if (not label or label in names or type(first) is not int or
                type(last) is not int or last < first):
            raise ValueError(f"Invalid or duplicate shot: {label}")
        names.add(label)
        length = last - first + 1
        lens, sensor = float(shot["brennweite_mm"]), float(shot["sensor_horizontal_mm"])
        if not all(math.isfinite(v) and v > 0 for v in (lens, sensor)):
            raise ValueError(f"Check the lens and sensor: {label}")
        fov = math.degrees(2 * math.atan(sensor / (2 * lens)))
        timeline.append({"id":label, "subject":shot["motiv"], "camera":shot["kamera"],
                         "movement":shot["bewegung"], "continuity":shot["anschluss"],
                         "first_film_frame":frame, "last_film_frame":frame+length-1,
                         "start_s":round(frame/fps, 6), "duration_s":round(length/fps, 6),
                         "horizontal_fov_degrees":round(fov, 2)})
        item = {"frames":str((path.parent / shot["frames"]).resolve()), "start":first, "end":last}
        if shot.get("pattern"):
            item["pattern"] = shot["pattern"]
        if "grade" in shot:
            item["grade"] = dict(shot["grade"])
            if item["grade"].get("lut"):
                item["grade"]["lut"] = str((path.parent / item["grade"]["lut"]).resolve())
        shots.append(item)
        frame += length
    if not shots:
        raise ValueError("The shot list is empty.")
    audio = [dict(cue, file=str((path.parent / cue["file"]).resolve())) for cue in film.get("audio", [])]
    save_json(staging / "schnitt.json", {"fps":fps, "shots":shots, "audio":audio})
    design = plan_fields({"gestaltung": film["gestaltung"]}, "film", english=True)["design"]
    save_json(staging / "zeitplan.json", {"title":film["titel"], "design":design,
              "fps":fps, "frame_count":frame, "duration_s":round(frame/fps, 6), "shots":timeline})


def variant(args, staging):
    if len(args.werte) < 2 or len(set(args.werte)) != len(args.werte) or not 1 <= args.skala <= 100:
        raise ValueError("Provide at least two distinct values and a scale from 1 to 100.")
    run_blender("produktion_blender.py", ["varianten", staging, "--field", args.feld,
                "--frame", args.bild, "--scale", args.skala, "--values", *args.werte], args.blend)


def pack(args, staging):
    run_blender("produktion_blender.py", ["packen", staging], args.blend)


def benchmark(args, staging):
    from PIL import Image, ImageChops, ImageStat
    if not 1 <= args.skala <= 100 or args.wiederholungen < 2:
        raise ValueError("Choose a scale from 1 to 100 and at least two measurement pairs.")
    options = ["renderzeiten", staging, "--scale", args.skala, "--repeats", args.wiederholungen]
    if args.bild is not None:
        options += ["--frame", args.bild]
    run_blender("produktion_blender.py", options, args.blend)
    path = staging / "bericht.json"
    report = json.loads(path.read_text(encoding="utf-8"))
    for row in report["vergleich"]:
        with Image.open(staging/"basis.png") as a, Image.open(staging/row["datei"]) as b:
            diff = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA"))
            means = ImageStat.Stat(diff).mean
            row["bilddifferenz_rgb_0_255"] = round(sum(means[:3])/3, 3)
            row["bilddifferenz_alpha_0_255"] = round(means[3],3)
    save_json(path, report)
    lines = [f"Render times at {report['aufloesung_px'][0]} × {report['aufloesung_px'][1]} pixels, frame {report['bild']}.",
             "A positive time difference means the variant rendered faster."]
    for row in report["vergleich"]:
        lines.append(f"{row['name']}: {row['differenz_s']:+.3f} s ({row['prozent']:+.1f} %), "
                     f"mean RGB difference {row['bilddifferenz_rgb_0_255']} out of 255, {row['richtung']}.")
    (staging/"messung.txt").write_text("\n".join(lines)+"\n", encoding="utf-8")


def motion(first, second, window, np):
    # Phase-only cross correlation; a shift of the second image to the right is positive.
    a, b = first.astype(float), second.astype(float)
    if min(a.std(), b.std()) < 2:
        return None
    cross = np.fft.rfft2((b-b.mean())*window) * np.fft.rfft2((a-a.mean())*window).conj()
    surface = np.fft.irfft2(cross / np.maximum(abs(cross), 1e-10), s=a.shape, axes=(0, 1))
    y, x = np.unravel_index(surface.argmax(), surface.shape)
    score = float(surface[y,x]) / max(float(surface.std()), 1e-8)
    if score < 8:
        return None
    h, w = a.shape
    return {"dx":int((x+w//2)%w-w//2), "dy":int((y+h//2)%h-h//2), "peak_sigma":round(score,1)}


def reference(args, staging):
    import numpy as np
    source = args.video.resolve(strict=True)
    if not 0 <= args.schwelle <= 100:
        raise ValueError("Choose a cut threshold from 0 to 100.")
    width, height = 160, 90
    window = np.outer(np.hanning(height), np.hanning(width))
    chain = (f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
             f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,format=yuv420p,"
             f"scdet=t={args.schwelle},metadata=mode=print:file=timing.txt,format=gray")
    frames, previous, two_back = [], None, None
    previous_hist = two_back_hist = None
    with tempfile.TemporaryDirectory(dir=staging) as tmp:
        with tempfile.TemporaryFile() as err:
            proc = subprocess.Popen([ffmpeg(), "-nostdin", "-hide_banner", "-loglevel", "error",
                "-protocol_whitelist", "file,pipe,crypto,data", "-i", str(source),
                "-map", "0:v:0", "-vf", chain, "-an", "-fps_mode", "passthrough",
                "-f", "rawvideo", "-pix_fmt", "gray", "-threads", "1", "pipe:1"],
                cwd=tmp, stdout=subprocess.PIPE, stderr=err)
            try:
                while raw := proc.stdout.read(width*height):
                    if len(raw) != width*height:
                        raise ValueError("Incomplete decoded frame")
                    image = np.frombuffer(raw, dtype=np.uint8).reshape(height, width)
                    change = None if previous is None else float(np.abs(image.astype(float)-previous).mean())
                    frames.append({"bild":len(frames), "mittlere_grauaenderung":None if change is None else round(change,2),
                                   "verschiebung":None if previous is None else motion(previous, image, window, np)})
                    frames[-1].update(helligkeit=round(float(image.mean()),2),
                                      schwarzanteil=round(float((image<8).mean()),4),
                                      weissanteil=round(float((image>247).mean()),4),
                                      kantensignal=round(float(abs(np.diff(image.astype(float),axis=1)).mean()),3))
                    frames[-1]["differenz_zum_vorvorbild"] = (None if two_back is None else
                        round(float(np.abs(image.astype(float)-two_back).mean()),2))
                    hist = np.bincount(image.ravel()//16,minlength=16)/image.size
                    frames[-1]["histogrammabstand"] = None if previous_hist is None else round(float(abs(hist-previous_hist).sum()/2),4)
                    frames[-1]["histogrammabstand_vorvorbild"] = None if two_back_hist is None else round(float(abs(hist-two_back_hist).sum()/2),4)
                    two_back_hist, previous_hist = previous_hist, hist
                    two_back, previous = previous, image
            finally:
                proc.stdout.close()
                result = proc.wait()
            if result:
                err.seek(0)
                raise ValueError(err.read().decode(errors="replace")[-1500:])
        timing = (Path(tmp) / "timing.txt").read_text(encoding="utf-8")
    index, cuts = -1, []
    for line in timing.splitlines():
        if line.startswith("frame:"):
            match = re.search(r"frame:(\d+).*?pts_time:\s*([\d.eE+-]+)", line)
            if not match:
                raise ValueError("Unreadable FFmpeg timestamp")
            index = int(match[1])
            frames[index]["zeit_s"] = float(match[2])
        elif line.startswith("lavfi.scd.score="):
            frames[index]["schnittwert"] = float(line.split("=", 1)[1])
        elif line.startswith("lavfi.scd.time=") and index > 0:
            cuts.append({"bild":index, "zeit_s":frames[index]["zeit_s"]})
            frames[index]["verschiebung_vor_schnittpruefung"] = frames[index]["verschiebung"]
            frames[index]["verschiebung"] = None
    if not frames or any("zeit_s" not in f for f in frames):
        raise ValueError("Frame count does not match the timeline.")
    save_json(staging/"referenz.json", {"quelle":str(source), "analyseraster":[width,height],
        "schnittschwelle":args.schwelle, "schnittkandidaten":cuts, "bilder":frames})


def loudness(path, initial, output=None):
    args = [ffmpeg(), "-nostdin", "-nostats", "-hide_banner",
            "-protocol_whitelist", "file,pipe,crypto,data", "-i", str(path), "-map", "0:a:0",
            "-vn", "-af", "loudnorm="+initial+":print_format=json"]
    args += ["-f", "null", "-"] if output is None else ["-ar", "48000", "-c:a", "pcm_s24le", str(output)]
    run = subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, encoding="utf-8", errors="replace")
    if run.returncode:
        raise ValueError(run.stderr[-1700:])
    parts = re.findall(r'\{\s*"input_i"[^}]+\}', run.stderr)
    if not parts:
        raise ValueError("FFmpeg returned no loudness measurement.")
    return json.loads(parts[-1])


def master(args, staging):
    source, ledger = args.audio.resolve(strict=True), args.quellen.resolve(strict=True)
    if not -70 <= args.lufs <= -5 or not -9 <= args.true_peak <= 0:
        raise ValueError("Specify target loudness from −70 to −5 LUFS and true peak from −9 to 0 dBTP.")
    with ledger.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=";")
        columns = ["datei","herkunft","urheber","lizenz_oder_eigene_aufnahme","nachweis","bearbeitung"]
        if reader.fieldnames != columns:
            raise ValueError("Use the source list format in templates/film/audioquellen.csv.")
        credits = list(reader)
    if not credits or any(not all(str(entry.get(key) or "").strip() for key in columns[:4]) for entry in credits):
        raise ValueError("Record at least one source with its file, origin, author and license.")
    base = f"I={args.lufs}:TP={args.true_peak}:LRA=11"
    first = loudness(source, base)
    mapping = {"input_i":"measured_I","input_lra":"measured_LRA","input_tp":"measured_TP",
               "input_thresh":"measured_thresh","target_offset":"offset"}
    if any(not math.isfinite(float(first[key])) for key in mapping):
        raise ValueError("No measurable program audio (signal may be silent or too short).")
    second = base + "".join(f":{out}={first[key]}" for key, out in mapping.items()) + ":linear=true"
    wav = staging / "master.wav"
    processing = loudness(source, second, wav)
    after = loudness(wav, base)
    shutil.copyfile(ledger, staging / "audioquellen.csv")
    save_json(staging / "mastering.json", {"quelle":str(source), "ziel_lufs":args.lufs, "grenze_dbtp":args.true_peak,
        "vorher":first, "verfahren":processing["normalization_type"], "nachher":after,
        "gemessen_lufs":float(after["input_i"]), "gemessen_dbtp":float(after["input_tp"]),
        "quellen":credits})


def main():
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="aktion", required=True)
    p = sub.add_parser("plan", help="Editable template with a shot list and source list")
    source = p.add_mutually_exclusive_group(required=True)
    source.add_argument("--title", "--titel", dest="titel", help="Title of the editable example template")
    source.add_argument("--briefing", type=Path, help="Custom brief with a goal and shot durations")
    p.set_defaults(func=plan)
    p = sub.add_parser("edit-plan", aliases=["schnittplan"], help="Generate a timeline, fields of view and an edit plan from the shot list")
    p.set_defaults(aktion="schnittplan")
    p.add_argument("plan", type=Path)
    p.set_defaults(func=cut_plan)
    p = sub.add_parser("variants", aliases=["varianten"], help="Vary one parameter and measure actual render times")
    p.set_defaults(aktion="varianten")
    p.add_argument("blend", type=Path)
    p.add_argument("--frame", "--bild", dest="bild", required=True, type=int)
    p.add_argument("--field", "--feld", dest="feld", required=True, value_aliases={"focal-length":"brennweite", "exposure":"belichtung"}, choices=["brennweite","belichtung","samples"])
    p.add_argument("--values", "--werte", dest="werte", required=True, nargs="+", type=float)
    p.add_argument("--scale", "--skala", dest="skala", default=50, type=int)
    p.set_defaults(func=variant)
    p = sub.add_parser("render-times", aliases=["renderzeiten"], help="Measure active Blender settings individually and compare with the baseline image")
    p.set_defaults(aktion="renderzeiten")
    p.add_argument("blend", type=Path)
    p.add_argument("--frame", "--bild", dest="bild", type=int)
    p.add_argument("--scale", "--skala", dest="skala", default=50, type=int)
    p.add_argument("--repeats", "--wiederholungen", dest="wiederholungen", default=3, type=int)
    p.set_defaults(func=benchmark)
    p = sub.add_parser("pack", aliases=["packen"], help="Create a self-contained Blender file with embedded resources")
    p.set_defaults(aktion="packen")
    p.add_argument("blend", type=Path)
    p.set_defaults(func=pack)
    p = sub.add_parser("reference", aliases=["referenz"], help="Identify potential cuts and measure two-dimensional motion in a video")
    p.set_defaults(aktion="referenz")
    p.add_argument("video", type=Path)
    p.add_argument("--threshold", "--schwelle", dest="schwelle", default=10.0, type=float)
    p.set_defaults(func=reference)
    p = sub.add_parser("master", help="Apply two-pass loudness normalization and record the sources")
    p.add_argument("audio", type=Path)
    p.add_argument("--sources", "--quellen", dest="quellen", required=True, type=Path)
    p.add_argument("--lufs", default=-23.0, type=float)
    p.add_argument("--true-peak", default=-1.0, type=float)
    p.set_defaults(func=master)
    for command in dict.fromkeys(sub.choices.values()):
        command.add_argument("--output", "--ausgabe", dest="ausgabe", required=True)
    args = parser.parse_args()
    target = new_path(args.ausgabe)
    with tempfile.TemporaryDirectory(prefix="produktion-", dir=target.parent) as tmp:
        staging = Path(tmp) / "ergebnis"
        staging.mkdir()
        args.func(args, staging)
        staging.rename(target)
    print(target)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
