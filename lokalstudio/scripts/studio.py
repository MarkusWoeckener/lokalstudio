"""Offline Blender rendering, image comparison and audiovisual editing."""
import argparse
import hashlib
import html
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


HERE = Path(__file__).resolve().parent


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def program(name, candidates):
    explicit = os.environ.get("LOKALSTUDIO_" + name.upper())
    for candidate in ([explicit] if explicit else [shutil.which(name), *candidates]):
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    raise ValueError(f"{name} fehlt. LOKALSTUDIO_{name.upper()} auf die Programmdatei setzen.")


def blender():
    folders = os.environ.get("ProgramFiles")
    candidates = sorted((Path(folders) / "Blender Foundation").glob("Blender */blender.exe"),
                        reverse=True) if folders else []
    return program("blender", candidates)


def ffmpeg():
    return program("ffmpeg", [])


def new_path(name):
    path = Path(name).resolve()
    if path.exists():
        raise ValueError(f"Ziel existiert bereits: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def run_blender(script, arguments, blend=None):
    cmd = [blender(), "--background", "--factory-startup", "--disable-autoexec", "--threads", "4"]
    if blend:
        cmd.append(str(Path(blend).resolve(strict=True)))
    subprocess.run([*cmd, "--python-exit-code", "1", "--python", str(HERE / script),
                    "--", *map(str, arguments)], check=True)


def render(args):
    dest = new_path(args.output)
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        staged = Path(tmp) / "frames"
        staged.mkdir()
        opts = []
        for name in ("start", "end", "scale", "samples"):
            value = getattr(args, name)
            if value is not None:
                opts.extend(["--" + name, value])
        run_blender("render_frames.py", [staged, *opts], args.blend)
        staged.rename(dest)


def review(args):
    dest = new_path(args.output)
    with Image.open(args.a) as first, Image.open(args.b) as second:
        a, b = first.convert("RGB"), second.convert("RGB")
    if a.size != b.size:
        raise ValueError("Für den Pixelvergleich müssen beide Bilder dieselben Abmessungen haben.")
    delta = ImageChops.difference(a, b)
    diff = ImageStat.Stat(delta)
    def exposure(img):
        hist = img.convert("L").histogram()
        return {"mean_luma_8bit": round(ImageStat.Stat(img.convert("L")).mean[0], 2),
                "dark_pct_below_8": round(100 * sum(hist[:8]) / sum(hist), 2),
                "bright_pct_above_247": round(100 * sum(hist[248:]) / sum(hist), 2)}
    report = {"first": str(Path(args.a).resolve()), "second": str(Path(args.b).resolve()),
              "size": a.size, "identical": delta.getbbox() is None,
              "mean_absolute_rgb_difference_8bit": round(sum(diff.mean) / 3, 3),
              "first_exposure": exposure(a), "second_exposure": exposure(b)}
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        staged = Path(tmp) / "review"
        staged.mkdir()
        sheet = Image.new("RGB", (a.width * 2, a.height))
        sheet.paste(a, (0, 0))
        sheet.paste(b, (a.width, 0))
        sheet.save(staged / "vergleich.png")
        (staged / "vergleich.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        staged.rename(dest)
    print(json.dumps(report, ensure_ascii=False))


def camera_views(args):
    dest = new_path(args.output)
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        staged = Path(tmp) / "ansichten"
        staged.mkdir()
        options = [item for camera in args.camera for item in ("--camera", camera)]
        if args.collection is not None:
            options.extend(["--collection", args.collection])
        run_blender("camera_views.py", [staged, "--scale", args.scale, *options], args.blend)
        manifest = json.loads((staged / "ansichten.json").read_text(encoding="utf-8"))
        cards = []
        for view in manifest["views"]:
            label = html.escape(view["camera"])
            file = view["file"]
            cards.append(f'<section><h2>{label}</h2><a href="{file}">'
                         f'<img src="{file}" alt="Einzelbild aus {label} vergrößern"></a></section>')
        scope = html.escape(args.collection or "Gesamte Szene")
        page = ('<!doctype html><html lang="de"><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Modellansichten</title><style>'
                'body{background:#181b20;color:white;font:1.25rem/1.5 system-ui;margin:2vw}'
                'main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,26rem),1fr));gap:1rem}'
                'img{display:block;width:100%;background:#677079}a:focus-visible{outline:4px solid gold}'
                '</style><h1>Modellansichten</h1><p>' + scope + '</p><main>'
                + ''.join(cards) + '</main></html>')
        (staged / "index.html").write_text(page, encoding="utf-8")
        staged.rename(dest)


def number(value, label, lower, upper):
    value = float(value)
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"Ungültiger Wert für {label}")
    return value


def assemble(args):
    planfile = Path(args.plan).resolve(strict=True)
    plan = json.loads(planfile.read_text(encoding="utf-8-sig"))
    fps = number(plan["fps"], "fps", 0.01, 240)
    dest = new_path(args.output)
    if dest.suffix.lower() != ".mp4":
        raise ValueError("Als Ausgabe eine .mp4-Datei angeben.")
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        folder = Path(tmp)
        count = 0
        size = None
        for shot in plan["shots"]:
            frames = planfile.parent / shot["frames"]
            if "pattern" in shot:
                pattern = shot["pattern"]
                if Path(pattern).name != pattern or not pattern.lower().endswith(".png"):
                    raise ValueError("Das Bildmuster muss ein PNG-Dateiname sein.")
                start, end = shot["start"], shot["end"]
                if pattern.format(frame=0) == pattern.format(frame=1):
                    raise ValueError("Im Muster fehlt die wechselnde Bildnummer {frame}.")
            else:
                pattern = "frame-{frame:06}.png"
                meta = json.loads((frames / "frames.json").read_text(encoding="utf-8-sig"))
                if not math.isclose(fps, meta["fps"], rel_tol=1e-6):
                    raise ValueError(f"Abweichende Bildrate in {frames}")
                start, end = shot.get("start", meta["start"]), shot.get("end", meta["end"])
                if start < meta["start"] or end > meta["end"]:
                    raise ValueError(f"Schnittbereich außerhalb der Bildfolge in {frames}")
            if start > end:
                raise ValueError(f"Ungültiger Schnittbereich in {frames}")
            for index in range(start, end + 1):
                source = frames / pattern.format(frame=index)
                with Image.open(source) as im:
                    if size and im.size != size:
                        raise ValueError(f"Abweichende Bildgröße in {source}")
                    size = im.size
                target = folder / f"{count:08}.png"
                try:
                    os.link(source, target)
                except OSError:
                    shutil.copyfile(source, target)
                count += 1
        if not count:
            raise ValueError("Der Schnittplan enthält keine Bilder.")
        cmd = [ffmpeg(), "-hide_banner", "-loglevel", "error", "-nostdin", "-framerate", str(fps),
               "-i", str(folder / "%08d.png")]
        filters = []
        cues = plan.get("audio", [])
        spatial_mix = any("pan" in cue for cue in cues)
        for i, cue in enumerate(cues, 1):
            sound = (planfile.parent / cue["file"]).resolve(strict=True)
            at = round(1000 * number(cue.get("at", 0), "Einsatz in Sekunden", 0, count/fps))
            db = number(cue.get("gain_db", 0), "Pegel in dB", -120, 24)
            distance = number(cue.get("distance_m", 1), "Entfernung in Metern", 1, 10000)
            db -= 20 * math.log10(distance)
            placement = ""
            if spatial_mix:
                pan = number(cue.get("pan", 0), "Stereoposition", -1, 1)
                placement = f"aformat=channel_layouts=stereo,stereotools=balance_out={pan},"
            cmd.extend(["-i", str(sound)])
            filters.append(f"[{i}:a]aresample=48000,{placement}volume={db}dB,adelay={at}:all=1[a{i}]")
        if filters:
            n = len(filters)
            mix = "".join(f"[a{i}]" for i in range(1, n+1))
            filters.append(f"{mix}amix=inputs={n}:normalize=0,alimiter=limit=0.95:latency=1,apad[mix]")
            cmd.extend(["-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[mix]",
                        "-c:a", "aac", "-ar", "48000", "-shortest"])
        else:
            cmd.extend(["-map", "0:v:0", "-an"])
        movie = folder / "film.mp4"
        video_filters = []
        if "grade" in plan:
            grade = plan["grade"]
            if not isinstance(grade, dict):
                raise ValueError("grade muss ein JSON-Objekt mit Farbparametern sein.")
            unknown = set(grade) - {"lut", "contrast", "brightness", "saturation", "gamma"}
            if unknown:
                raise ValueError(f"Unbekannte Farbkorrektur: {sorted(unknown)}")
            if "lut" in grade:
                source_lut = (planfile.parent / grade["lut"]).resolve(strict=True)
                if source_lut.suffix.lower() != ".cube":
                    raise ValueError("Eine 3D-LUT im .cube-Format angeben.")
                shutil.copyfile(source_lut, folder / "studio.cube")
                video_filters.append("lut3d=file=studio.cube")
            contrast = number(grade.get("contrast", 1), "Kontrast", 0, 4)
            bright = number(grade.get("brightness", 0), "Helligkeit", -1, 1)
            sat = number(grade.get("saturation", 1), "Sättigung", 0, 3)
            gamma = number(grade.get("gamma", 1), "Gamma", 0.1, 10)
            if (contrast, bright, gamma) != (1, 0, 1):
                video_filters.append(f"eq=contrast={contrast}:brightness={bright}:gamma={gamma}")
            if sat != 1:
                video_filters.append(f"hue=s={sat}")
        video_filters.append("pad=ceil(iw/2)*2:ceil(ih/2)*2")
        cmd.extend(["-t", str(count / fps), "-vf", ",".join(video_filters),
                    "-c:v", "libx264", "-threads", "4", "-pix_fmt", "yuv420p", "-crf", "18",
                    "-movflags", "+faststart", str(movie)])
        subprocess.run(cmd, check=True, cwd=folder)
        movie.rename(dest)
    print(f"{dest}: {count} Bilder, {fps:g} fps, {count/fps:.3f} s")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("example", help="Bearbeitbare Blender-Szene mit Kamerafahrt erstellen")
    new.add_argument("output")
    new.add_argument("--roughness", type=float, default=0.72)
    new.add_argument("--mist", type=float, default=0)
    frames = sub.add_parser("render", help="Blender-Datei in einen neuen PNG-Bildordner rendern")
    frames.add_argument("blend")
    frames.add_argument("output")
    frames.add_argument("--start", type=int)
    frames.add_argument("--end", type=int)
    frames.add_argument("--scale", type=int, help="Auflösung in Prozent")
    frames.add_argument("--samples", type=int, help="Cycles-Samples je Pixel")
    views = sub.add_parser("views", help="Standbild aus benannten Szenenkameras, optional für eine Sammlung")
    views.add_argument("blend")
    views.add_argument("output")
    views.add_argument("--camera", action="append", required=True, help="Exakter Kameraname, wiederholbar")
    views.add_argument("--collection", help="Sammlung einschließlich ihrer Untersammlungen")
    views.add_argument("--scale", type=int, choices=range(1, 101), metavar="1–100", default=100)
    asset = sub.add_parser("asset", help="Modell vermessen, prüfen und optional als GLB und vier Ansichten ausgeben")
    asset.add_argument("blend")
    asset.add_argument("output")
    asset.add_argument("--prefix", action="append", default=[])
    asset.add_argument("--glb", action="store_true")
    asset.add_argument("--views", action="store_true")
    compare = sub.add_parser("compare", help="Zwei Bilder bei identischen Abmessungen vergleichen")
    compare.add_argument("a")
    compare.add_argument("b")
    compare.add_argument("output")
    cut = sub.add_parser("cut", help="Schnitte und Tonspuren aus JSON zu MP4 zusammenführen")
    cut.add_argument("plan")
    cut.add_argument("output")
    args = parser.parse_args()
    if args.command == "example":
        run_blender("build_arch.py", [new_path(args.output), "--roughness", args.roughness, "--mist", args.mist])
    elif args.command == "render":
        if args.scale is not None and not 1 <= args.scale <= 100:
            parser.error("Auflösung muss zwischen 1 und 100 Prozent liegen")
        if args.samples is not None and args.samples < 1:
            parser.error("Mindestens ein Sample angeben")
        render(args)
    elif args.command == "views":
        camera_views(args)
    elif args.command == "asset":
        dest = new_path(args.output)
        with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
            staged = Path(tmp) / "modell"
            staged.mkdir()
            opts = [item for prefix in args.prefix for item in ("--prefix", prefix)]
            if args.glb:
                opts.append("--glb")
            if args.views:
                opts.append("--views")
            run_blender("asset.py", [staged, *opts], args.blend)
            staged.rename(dest)
    elif args.command == "compare":
        review(args)
    else:
        assemble(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
