"""Offline Blender rendering, image comparison and audiovisual editing."""
from cli_help import ArgumentParser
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

from blender_launch import blender, program, threads


HERE = Path(__file__).resolve().parent
DEVICES = ("auto", "cpu", "gpu")
CUT_REPORT_SCHEMA = "lokalstudio.cut.v1"
CUT_SOURCES_TAG = "lokalstudio_cut_sources_sha256"


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def ffmpeg():
    return program("ffmpeg", [])


def new_path(name):
    path = Path(name).resolve()
    if path.exists():
        raise ValueError(f"Destination already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def run_blender(script, arguments, blend=None):
    cmd = [blender(), "--background", "--factory-startup", "--disable-autoexec", "--threads", str(threads())]
    if blend:
        cmd.append(str(Path(blend).resolve(strict=True)))
    try:
        subprocess.run([*cmd, "--python-exit-code", "1", "--python", str(HERE / script),
                        "--", *map(str, arguments)], check=True)
    except subprocess.CalledProcessError as error:
        if crashed(error.returncode) and os.environ.get("LOKALSTUDIO_DEVICE", "").lower() != "cpu":
            print("Blender crashed. If it was rendering on a graphics card, repeat the command with "
                  "LOKALSTUDIO_DEVICE=cpu.", file=sys.stderr)
        raise


def crashed(code):
    """Blender ends with 1 for a script error and 2 for invalid arguments."""
    return code not in (0, 1, 2)


def processor_after_crash(code):
    """Environment for repeating a crashed render. A graphics driver can end Blender without an error."""
    return dict(LOKALSTUDIO_DEVICE="cpu", LOKALSTUDIO_DEVICE_REASON=f"Blender crashed with code {code}.")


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
        try:
            run_blender("render_frames.py", [staged, *opts], args.blend)
        except subprocess.CalledProcessError as error:
            if not crashed(error.returncode) or os.environ.get("LOKALSTUDIO_DEVICE", "").lower() == "cpu":
                raise
            os.environ.update(processor_after_crash(error.returncode))
            shutil.rmtree(staged)
            staged.mkdir()
            run_blender("render_frames.py", [staged, *opts], args.blend)
        staged.rename(dest)


def reflection_sweep(args):
    if not all(math.isfinite(v) for v in [args.width, *args.target, *args.view]):
        raise ValueError("Supply finite inspection coordinates and width.")
    if args.width <= 0 or not any(args.view):
        raise ValueError("Supply a positive view width and a nonzero view direction.")
    dest = new_path(args.output)
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        staged = Path(tmp) / "sweep"
        for label, blend in (("before", args.before), ("after", args.after)):
            folder = staged / label
            folder.mkdir(parents=True)
            run_blender("reflection_sweep.py", [folder, args.object, args.width, *args.target, *args.view], blend)
        staged.rename(dest)


def review(args):
    dest = new_path(args.output)
    with Image.open(args.a) as first, Image.open(args.b) as second:
        a, b = first.convert("RGB"), second.convert("RGB")
    if a.size != b.size:
        raise ValueError("Pixel comparison requires two images with identical dimensions.")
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
        sheet.save(staged / "comparison.png")
        (staged / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        staged.rename(dest)
    print(json.dumps(report, ensure_ascii=False))


def camera_views(args):
    dest = new_path(args.output)
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        staged = Path(tmp) / "views"
        staged.mkdir()
        options = [item for camera in args.camera for item in ("--camera", camera)]
        if args.collection is not None:
            options.extend(["--collection", args.collection])
        run_blender("camera_views.py", [staged, "--scale", args.scale, *options], args.blend)
        manifest = json.loads((staged / "views.json").read_text(encoding="utf-8"))
        cards = []
        for view in manifest["views"]:
            label = html.escape(view["camera"])
            file = view["file"]
            cards.append(f'<section><h2>{label}</h2><a href="{file}">'
                         f'<img src="{file}" alt="Enlarge the frame from {label}"></a></section>')
        scope = html.escape(args.collection or "Entire scene")
        page = ('<!doctype html><html lang="en"><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<title>Model views</title><style>'
                'body{background:#181b20;color:white;font:1.25rem/1.5 system-ui;margin:2vw}'
                'main{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,26rem),1fr));gap:1rem}'
                'img{display:block;width:100%;background:#677079}a:focus-visible{outline:4px solid gold}'
                '</style><h1>Model views</h1><p>' + scope + '</p><main>'
                + ''.join(cards) + '</main></html>')
        (staged / "index.html").write_text(page, encoding="utf-8")
        staged.rename(dest)


def number(value, label, lower, upper):
    value = float(value)
    if not math.isfinite(value) or not lower <= value <= upper:
        raise ValueError(f"Invalid value for {label}")
    return value


def cut_report_path(movie):
    return movie.with_name(movie.name + ".cut.json")


def legacy_name(path, *older):
    """Return path, or an existing file with an earlier German name in the same folder."""
    path = Path(path)
    if not path.exists():
        for name in older:
            if (path.parent / name).exists():
                return path.parent / name
    return path


def cut_sources_sha256(segments):
    source_list = json.dumps(segments, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(source_list).hexdigest()


def assemble(args):
    planfile = Path(args.plan).resolve(strict=True)
    plan = json.loads(planfile.read_text(encoding="utf-8-sig"))
    fps = number(plan["fps"], "fps", 0.01, 240)
    dest = new_path(args.output)
    if dest.suffix.lower() != ".mp4":
        raise ValueError("Choose an .mp4 file for output.")
    report = cut_report_path(dest)
    if report.exists():
        raise ValueError(f"Destination already exists: {report}")
    with tempfile.TemporaryDirectory(prefix="studio-", dir=dest.parent) as tmp:
        folder = Path(tmp)
        count = 0
        size = None
        segments = []
        for shot in plan["shots"]:
            frames = planfile.parent / shot["frames"]
            expected_hashes = None
            if "pattern" in shot:
                pattern = shot["pattern"]
                if Path(pattern).name != pattern or not pattern.lower().endswith(".png"):
                    raise ValueError("The frame pattern must be a PNG filename.")
                start, end = shot["start"], shot["end"]
                if pattern.format(frame=0) == pattern.format(frame=1):
                    raise ValueError("The pattern must include the variable frame number {frame}.")
            else:
                pattern = "frame-{frame:06}.png"
                meta = json.loads((frames / "frames.json").read_text(encoding="utf-8-sig"))
                if "bildbelege" in meta:
                    # Earlier render reports identify each PNG by frame number alone.
                    expected_hashes = {r.get("file", pattern.format(frame=r["frame"])): r["sha256"]
                                       for r in meta["bildbelege"]}
                    if len(expected_hashes) != len(meta["bildbelege"]):
                        raise ValueError(f"Duplicate frame evidence in {frames}")
                if not math.isclose(fps, meta["fps"], rel_tol=1e-6):
                    raise ValueError(f"Frame rate mismatch in {frames}")
                start, end = shot.get("start", meta["start"]), shot.get("end", meta["end"])
                if start < meta["start"] or end > meta["end"]:
                    raise ValueError(f"Cut range outside the frame sequence in {frames}")
            if start > end:
                raise ValueError(f"Invalid cut range in {frames}")
            checksums = []
            for index in range(start, end + 1):
                source = frames / pattern.format(frame=index)
                target = folder / f"{count:08}.png"
                shutil.copyfile(source, target)
                with Image.open(target) as im:
                    if size and im.size != size:
                        raise ValueError(f"Frame dimensions differ in {source}")
                    size = im.size
                checksum = digest(target)
                if expected_hashes is not None and expected_hashes.get(source.name) != checksum:
                    raise ValueError(f"Frame no longer matches the render report: {source}")
                checksums.append(checksum)
                count += 1
            segments.append(checksums)
        if not count:
            raise ValueError("The edit plan contains no frames.")
        cmd = [ffmpeg(), "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror",
               "-progress", "pipe:1", "-framerate", str(fps),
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
            # The output duration trims the padded audio. -shortest can cut the final video frame.
            cmd.extend(["-filter_complex", ";".join(filters), "-map", "0:v:0", "-map", "[mix]",
                        "-c:a", "aac", "-ar", "48000"])
        else:
            cmd.extend(["-map", "0:v:0", "-an"])
        movie = folder / "film.mp4"
        video_filters = []
        if "grade" in plan:
            grade = plan["grade"]
            if not isinstance(grade, dict):
                raise ValueError("grade must be a JSON object with color parameters.")
            unknown = set(grade) - {"lut", "contrast", "brightness", "saturation", "gamma"}
            if unknown:
                raise ValueError(f"Unknown color correction: {sorted(unknown)}")
            if "lut" in grade:
                source_lut = (planfile.parent / grade["lut"]).resolve(strict=True)
                if source_lut.suffix.lower() != ".cube":
                    raise ValueError("Specify a 3D LUT in .cube format.")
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
                    "-metadata", f"{CUT_SOURCES_TAG}={cut_sources_sha256(segments)}",
                    "-movflags", "+faststart+use_metadata_tags", str(movie)])
        finished = subprocess.run(cmd, check=True, cwd=folder, stdout=subprocess.PIPE, text=True)
        progress = dict(line.split("=", 1) for line in finished.stdout.splitlines() if "=" in line)
        if progress.get("progress") != "end" or int(progress.get("frame", "0")) != count:
            raise ValueError(f"The MP4 did not contain all {count} staged frames.")
        record = {"schema": CUT_REPORT_SCHEMA, "sha256": digest(movie), "abschnitte": segments}
        report_file = report.open("x", encoding="utf-8")
        try:
            with report_file:
                json.dump(record, report_file)
            if dest.exists():
                raise ValueError(f"Destination already exists: {dest}")
            movie.rename(dest)
        except BaseException:
            report.unlink(missing_ok=True)
            raise
    print(f"{dest}: {count} frames, {fps:g} fps, {count/fps:.3f} s")


def main():
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("example", help="Create an editable Blender scene with a moving camera")
    new.add_argument("output")
    new.add_argument("--roughness", type=float, default=0.72)
    new.add_argument("--mist", type=float, default=0)
    frames = sub.add_parser("render", help="Render a Blender file to a new directory of PNG frames")
    frames.add_argument("blend")
    frames.add_argument("output")
    frames.add_argument("--start", type=int)
    frames.add_argument("--end", type=int)
    frames.add_argument("--scale", type=int, help="Resolution as a percentage")
    frames.add_argument("--samples", type=int, help="Cycles samples per pixel")
    frames.add_argument("--device", choices=DEVICES, help="Render device (default: auto)")
    views = sub.add_parser("views", help="Render a still from named scene cameras, optionally for a single collection")
    views.add_argument("blend")
    views.add_argument("output")
    views.add_argument("--camera", action="append", required=True, help="Exact camera name (repeatable)")
    views.add_argument("--collection", help="Collection including its subcollections")
    views.add_argument("--scale", type=int, choices=range(1, 101), metavar="1–100", default=100)
    views.add_argument("--device", choices=DEVICES, help="Render device (default: auto)")
    asset = sub.add_parser("asset", help="Measure and check a model, optionally exporting a GLB and four views")
    asset.add_argument("blend")
    asset.add_argument("output")
    asset.add_argument("--prefix", action="append", default=[])
    asset.add_argument("--glb", action="store_true")
    asset.add_argument("--views", action="store_true")
    sweep = sub.add_parser("reflection-sweep", help="Inspect two mesh revisions under the same moving strip light")
    sweep.add_argument("before", help="Original project .blend")
    sweep.add_argument("after", help="Corrected project .blend")
    sweep.add_argument("object", help="Mesh name in both scenes")
    sweep.add_argument("output")
    sweep.add_argument("--target", nargs=3, type=float, required=True, metavar=("X", "Y", "Z"),
                       help="World-space point at the center of the inspected surface")
    sweep.add_argument("--view", nargs=3, type=float, required=True, metavar=("X", "Y", "Z"),
                       help="Direction from the target toward the camera")
    sweep.add_argument("--width", type=float, required=True, help="View width in Blender units")
    compare = sub.add_parser("compare", help="Compare two images with identical dimensions")
    compare.add_argument("a")
    compare.add_argument("b")
    compare.add_argument("output")
    cut = sub.add_parser("cut", help="Combine cuts and audio tracks from JSON into an MP4")
    cut.add_argument("plan")
    cut.add_argument("output")
    args = parser.parse_args()
    if getattr(args, "device", None):
        os.environ["LOKALSTUDIO_DEVICE"] = args.device
    if args.command == "example":
        run_blender("build_arch.py", [new_path(args.output), "--roughness", args.roughness, "--mist", args.mist])
    elif args.command == "render":
        if args.scale is not None and not 1 <= args.scale <= 100:
            parser.error("Resolution must be between 1 and 100 percent")
        if args.samples is not None and args.samples < 1:
            parser.error("Specify at least one sample")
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
    elif args.command == "reflection-sweep":
        reflection_sweep(args)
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
