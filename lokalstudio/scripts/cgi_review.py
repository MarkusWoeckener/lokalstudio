"""Check each frame for a named CGI artifact and its desired replacement feature."""

from cli_help import ArgumentParser
from plan_fields import INDICATOR_METRICS, plan_fields
import functools
import hashlib
import json
import math
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, UnidentifiedImageError
from acceptance import visible_rgb, read, save
from image_direction import crop, model
from vision_setup import ROOT, MODEL
from studio import digest, ffmpeg, new_path


def images(source, width, scratch, times):
    try:
        image = Image.open(source)
    except UnidentifiedImageError:
        image = None
    if image is not None:
        with image:
            if getattr(image, "n_frames", 1) == 1:
                image = visible_rgb(image)
                if image.width > width:
                    image = image.resize(
                        (width, max(1, round(image.height * width / image.width))), Image.Resampling.LANCZOS
                    )
                times.append(0.0)
                yield image
                return
    args = [
        ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-nostats",
        "-xerror",
        "-i",
        str(source),
        "-map",
        "0:v:0",
        "-vf",
        f"scale=w='min({width},iw)':h=-1,showinfo",
        "-fps_mode",
        "passthrough",
        "-f",
        "image2pipe",
        "-c:v",
        "pam",
        "-pix_fmt",
        "rgba",
        "pipe:1",
    ]
    with (
        (scratch / "ffmpeg.log").open("w+b") as log,
        subprocess.Popen(args, stdout=subprocess.PIPE, stderr=log) as proc,
    ):
        try:
            while True:
                magic = proc.stdout.readline()
                if not magic:
                    break
                if magic != b"P7\n":
                    raise ValueError("Invalid RGB frame stream.")
                header = {}
                for line in proc.stdout:
                    if line.strip() == b"ENDHDR":
                        break
                    key, value = line.split(None, 1)
                    header[key] = value.strip()
                w, h = int(header[b"WIDTH"]), int(header[b"HEIGHT"])
                if header.get(b"DEPTH") != b"4" or header.get(b"MAXVAL") != b"255":
                    raise ValueError("Invalid RGB bit depth.")
                raw = proc.stdout.read(w * h * 4)
                if len(raw) != w * h * 4:
                    raise ValueError("The RGB stream ended early.")
                yield visible_rgb(Image.frombytes("RGBA", (w, h), raw))
        finally:
            proc.stdout.close()
        status = proc.wait()
        log.seek(0)
        for line in log:
            match = re.search(rb"Parsed_showinfo_[^\n]+?\bn:\s*\d+[^\n]*?pts_time:\s*([-+.\deE]+)", line)
            if match:
                times.append(float(match[1]))
        if status:
            raise ValueError("FFmpeg could not fully decode the film.")


def measurement(luma, spec):
    kind = spec["merkmal"]
    if kind == "helligkeit":
        return float(luma.mean())
    if kind == "kontrast":
        return float(luma.std())
    if kind == "hellclip_anteil":
        return float((luma >= 250).mean())
    if kind == "dunkelclip_anteil":
        return float((luma <= 5).mean())
    if kind == "kantenmittel":
        diffs = [np.abs(np.diff(luma, axis=i)).ravel() for i, n in enumerate(luma.shape) if n > 1]
        if not diffs:
            raise ValueError("Edge measurement requires at least two pixels.")
        return float(np.mean(np.concatenate(diffs)))
    if kind == "periodenabweichung":
        dx, dy = spec["versatz_px"]
        h, w = luma.shape
        if (
            type(dx) is not int
            or type(dy) is not int
            or not (abs(dx) < w and abs(dy) < h)
            or (dx == dy == 0)
        ):
            raise ValueError("Use a nonzero period offset that fits inside the review crop.")
        a = luma[max(0, dy) : min(h, h + dy), max(0, dx) : min(w, w + dx)]
        b = luma[max(0, -dy) : min(h, h - dy), max(0, -dx) : min(w, w - dx)]
        return float(np.abs(a - b).mean())
    raise ValueError("Unknown CGI metric: " + kind)


def inspect(predicate, picture, luma, ask):
    if "frage" in predicate and "messungen" not in predicate:
        return ask(predicate["frage"], picture)
    rows = predicate.get("messungen", [])
    if "frage" in predicate or not rows:
        raise ValueError("Provide a visual question or at least one measurement limit for each artifact and replacement.")
    evidence = []
    for spec in rows:
        lo, hi = spec["bereich"]
        if not math.isfinite(lo) or not math.isfinite(hi) or lo > hi:
            raise ValueError("Invalid measurement range.")
        value = measurement(luma, spec)
        evidence.append(
            dict(metric=INDICATOR_METRICS[spec["merkmal"]], value=value, range=[lo, hi], passed=lo <= value <= hi)
        )
    return {"passed": all(m["passed"] for m in evidence), "measurements": evidence}


def scan(source, plan, stage, runtime, width):
    if not plan["regeln"] or len({r["name"] for r in plan["regeln"]}) != len(plan["regeln"]):
        raise ValueError("Define unique rules with an artifact and a replacement feature.")
    fingerprint = digest(source)
    if plan.get("quelle_sha256", fingerprint) != fingerprint:
        raise ValueError("Input file checksum does not match the expected value.")
    times = []
    rows = []
    windows = []
    active = {}
    thumbs = {}
    frame_counts = {}
    model_calls = 0
    with tempfile.TemporaryDirectory(dir=stage.parent) as t:
        scratch = Path(t)

        # Reuse identical observations only for the same question and same visible RGB pixels.
        @functools.lru_cache(maxsize=64)
        def infer(question, size, checksum):
            nonlocal model_calls
            model_calls += 1
            raw = model(
                scratch / "pruefbild.png",
                "Use only the visible pixels. Question: "
                + question
                + " Start with YES, NO or UNCLEAR. Give a short reason in English based on visible evidence.",
                runtime,
                90,
                grammar=r'root ::= ("YES" | "NO" | "UNCLEAR") ": " [^\r\n]+',
            )
            first = re.match(r"^\s*\**(yes|no|unclear)\b", raw, re.I)
            value = {"yes": True, "no": False}.get(first[1].lower()) if first else None
            return {"passed": value, "model_answer": raw}

        def ask(q, pic):
            if not isinstance(q, str) or not q.strip():
                raise ValueError("The visual question is empty.")
            pic = pic.copy()
            pic.thumbnail((720, 720))
            pic.save(scratch / "pruefbild.png")
            return infer(q, pic.size, hashlib.sha256(pic.tobytes()).digest())

        frames = images(source, width, scratch, times)
        try:
            for index, img in enumerate(frames):
                decisions = []
                for rule in plan["regeln"]:
                    name = rule["name"]
                    pic = crop(img, rule.get("region", [0, 0, 1, 1]))
                    luma = np.asarray(pic.convert("L"), dtype=np.float32)
                    tell = inspect(rule["indiz"], pic, luma, ask)
                    replacement = inspect(rule["ersatz"], pic, luma, ask)
                    if tell["passed"] is True:
                        state = "indicator_found"
                    elif replacement["passed"] is False:
                        state = "replacement_missing"
                    elif tell["passed"] is None or replacement["passed"] is None:
                        state = "recheck"
                    else:
                        state = "passed"
                    decisions.append(dict(name=name, status=state, indicator=tell, replacement=replacement))
                    if state != "passed":
                        key = name, state
                        if name not in active or active[name]["status"] != state:
                            if key not in thumbs:
                                imgname = f"fund-{len(thumbs) + 1:03d}.png"
                                pic.save(stage / imgname)
                                thumbs[key] = (index, imgname)
                            proof, filename = thumbs[key]
                            active[name] = dict(rule=name, status=state, start=index, end=index)
                            if proof == index:
                                active[name].update(evidence_image=filename)
                            windows.append(active[name])
                        else:
                            active[name]["end"] = index
                    else:
                        active.pop(name, None)
                    frame_counts[state] = frame_counts.get(state, 0) + 1
                rows.append(dict(frame=index, rules=decisions, analysis_px=img.size))
        finally:
            frames.close()
    if not rows or len(rows) != len(times):
        raise ValueError("Frame timestamps must cover every frame without gaps.")
    if digest(source) != fingerprint:
        raise ValueError("The input file changed during analysis.")
    for row, t in zip(rows, times):
        row["time_s"] = t
    for win in windows:
        win.update(start_s=times[win["start"]], last_frame_s=times[win["end"]])
    return dict(
        source=str(source.resolve()),
        sha256=fingerprint,
        rules=plan_fields({"regeln": plan["regeln"]}, "indicators", english=True)["rules"],
        frame_count=len(rows),
        model=MODEL if model_calls else None,
        model_calls=model_calls,
        passed=not windows,
        count_by_status=frame_counts,
        hit_windows=windows,
        frames=rows,
    )


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("medium", type=Path)
    p.add_argument("plan", type=Path)
    p.add_argument("ziel", metavar="destination")
    p.add_argument(
        "--width", "--breite", dest="breite",
        type=int,
        default=640,
        help="Maximum analysis width in pixels (images are only downscaled).",
    )
    p.add_argument("--runtime", "--laufzeit", dest="laufzeit", type=Path, default=ROOT)
    p.add_argument("--binding", "--verbindlich", dest="verbindlich", action="store_true")
    a = p.parse_args()
    if a.breite < 2:
        p.error("Use an analysis width of at least two pixels.")
    dest = new_path(a.ziel)
    with tempfile.TemporaryDirectory(dir=dest.parent) as t:
        stage = Path(t) / "scan"
        stage.mkdir()
        report = scan(a.medium, plan_fields(read(a.plan), 'indicators'), stage, a.laufzeit, a.breite)
        report["plan_sha256"] = digest(a.plan)
        save(stage / "findings.json", report)
        stage.rename(dest)
    print(f"{report['frame_count']} frames, {len(report['hit_windows'])} matching windows.")
    return 2 if a.verbindlich and not report["passed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
