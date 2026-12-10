"""Compare two finished edits by decoded streams, cut timing, camera motion and shot duration."""

from cli_help import ArgumentParser
import json
from pathlib import Path
import re
import subprocess
import tempfile
from types import SimpleNamespace
import numpy as np
from produktion import reference
from studio import ffmpeg, new_path


def streams(path):
    cmd = [
        ffmpeg(),
        "-nostdin",
        "-hide_banner",
        "-xerror",
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-map",
        "0:a:0?",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(
        cmd, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL, encoding="utf8", errors="replace"
    )
    if res.returncode:
        raise ValueError(path.name + " failed to decode: " + res.stderr[-900:])
    first = res.stderr.split("Stream mapping:")[0]
    v = next((l for l in first.splitlines() if "Stream #" in l and "Video:" in l), "")
    dims = re.search(r"(?:^|, )([1-9]\d*)x([1-9]\d*)\b", v)
    rate = re.search(r"([\d.]+) fps", v)
    if not dims:
        raise ValueError("Missing frame dimensions in the stream.")
    aud = next((l for l in first.splitlines() if "Stream #" in l and "Audio:" in l), "")
    result = dict(
        bildgroesse=list(map(int, dims.groups())), fps=float(rate[1]) if rate else None, ton=bool(aud)
    )
    if aud:
        raw = subprocess.run(
            [
                ffmpeg(),
                "-nostdin",
                "-v",
                "error",
                "-i",
                str(path),
                "-vn",
                "-map",
                "0:a:0",
                "-ac",
                "1",
                "-ar",
                "8000",
                "-f",
                "f32le",
                "pipe:1",
            ],
            capture_output=True,
            check=True,
        ).stdout
        x = np.frombuffer(raw, dtype="<f4")
        result.update(tondauer_s=len(x) / 8000, ton_rms=float(np.sqrt(np.mean(x * x))) if len(x) else 0)
    return result


def analyse(path, threshold, tmp):
    reference(SimpleNamespace(video=path, schwelle=threshold), tmp)
    data = json.loads((tmp / "reference.json").read_text("utf8"))
    frames = data["bilder"]
    stream = streams(path)
    pts = np.array([f["zeit_s"] for f in frames])
    step = 1 / stream["fps"] if stream["fps"] else (float(np.median(np.diff(pts))) if len(pts) > 1 else 0)
    end = float(pts[-1] + step)
    cuts = [c["zeit_s"] for c in data["schnittkandidaten"]]
    still = [f["bild"] for f in frames if f["mittlere_grauaenderung"] == 0]
    breakdown = []
    for left, right in zip([0, *cuts], [*cuts, end]):
        segment = [f for f in frames if left <= f["zeit_s"] < right]
        if not segment:
            continue
        dx = [f["verschiebung"]["dx"] for f in segment if f["verschiebung"]]
        dy = [f["verschiebung"]["dy"] for f in segment if f["verschiebung"]]
        luma = [f["helligkeit"] for f in segment]
        notes = []
        if any(f["schwarzanteil"] > 0.90 for f in segment):
            notes.append("Nearly black frame. Check the lighting and any planned fades to black.")
        if any(f["weissanteil"] > 0.90 for f in segment):
            notes.append("Nearly white frame. Check for flashes, cuts and exposure changes.")
        if len(luma) > 2 and any(
            abs(luma[i] - (luma[i - 1] + luma[i + 1]) / 2) > 35 for i in range(1, len(luma) - 1)
        ):
            notes.append(
                "Isolated brightness spike. Check adjacent frames and smooth the lighting curve if the flicker is unintended."
            )
        breakdown.append(
            dict(
                von_s=left,
                bis_s=right,
                verschiebung_median_px=[float(np.median(dx)), float(np.median(dy))] if dx else None,
                helligkeit_min_max=[min(luma), max(luma)],
                kante_start_ende=[segment[0]["kantensignal"], segment[-1]["kantensignal"]],
                pruefhinweise=notes,
            )
        )
    return dict(
        **stream,
        bilder=len(frames),
        dauer_s=end,
        schnitte_s=cuts,
        einstellungen_s=np.diff([0, *cuts, end]).tolist(),
        einstellungsanalyse=breakdown,
        identische_folgebilder=still,
        zeitachse_monoton=bool(np.all(np.diff(pts) > 0)),
    ), frames


def compare(target, ref, threshold, limit_t, limit_motion, need_audio):
    with tempfile.TemporaryDirectory() as td:
        candidate, cf = analyse(target, threshold, Path(td))
        base, bf = analyse(ref, threshold, Path(td))
    issues = []
    cuts = candidate["schnitte_s"]
    other = base["schnitte_s"]
    if len(cuts) != len(other) or any(abs(x - y) > limit_t for x, y in zip(cuts, other)):
        issues.append("Cut sequence")
    if abs(candidate["dauer_s"] - base["dauer_s"]) > limit_t:
        issues.append("Duration")
    if candidate["bilder"] != base["bilder"] or not candidate["zeitachse_monoton"]:
        issues.append("Frame sequence")
    if candidate["bildgroesse"] != base["bildgroesse"]:
        issues.append("Frame dimensions")
    if not candidate["ton"] and (need_audio or base["ton"]):
        issues.append("Missing audio track")
    if candidate["ton"] and abs(candidate["tondauer_s"] - candidate["dauer_s"]) > max(limit_t, 0.10):
        issues.append("Video/audio duration")
    if (
        candidate["ton"]
        and candidate["ton_rms"] < 0.0001
        and (need_audio or base.get("ton_rms", 0) > 0.0001)
    ):
        issues.append("Silent audio track")
    diffs = []
    unmatched = 0
    for a, b in zip(cf, bf):
        if abs(a["zeit_s"] - b["zeit_s"]) > limit_t:
            continue
        x, y = a["verschiebung"], b["verschiebung"]
        if (x is None) != (y is None):
            unmatched += 1
        if x and y:
            diffs.append(float(np.hypot(x["dx"] - y["dx"], x["dy"] - y["dy"])))
    p95 = float(np.percentile(diffs, 95)) if diffs else None
    if p95 is not None and p95 > limit_motion:
        issues.append("Motion path")
    if unmatched > max(1, 0.1 * len(bf)):
        issues.append("Measurable motion differs")
    if len(candidate["identische_folgebilder"]) > len(base["identische_folgebilder"]) + 1:
        issues.append("Extra still frames")
    return dict(
        bestanden=not issues,
        befunde=issues,
        referenz=base,
        film=candidate,
        bewegung_gemessene_paare=len(diffs),
        bewegung_einseitig_messbar=unmatched,
        bewegung_fehler_p95_px_160x90=p95,
    )


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("referenz", metavar="reference", type=Path)
    p.add_argument("film", type=Path)
    p.add_argument("bericht", metavar="report")
    p.add_argument("--cut-threshold", "--schnittschwelle", dest="schnittschwelle", type=float, default=8)
    p.add_argument("--timing-error", "--zeitfehler", dest="zeitfehler", type=float, default=0.05)
    p.add_argument("--motion-error", "--bewegungsfehler", dest="bewegungsfehler", type=float, default=2)
    p.add_argument("--require-audio", "--ton-erforderlich", dest="ton_erforderlich", action="store_true")
    a = p.parse_args()
    target = new_path(a.bericht)
    result = compare(
        a.film, a.referenz, a.schnittschwelle, a.zeitfehler, a.bewegungsfehler, a.ton_erforderlich
    )
    target.write_text(json.dumps(result, indent=2, ensure_ascii=False), "utf8")
    print("Passed" if result["bestanden"] else ", ".join(result["befunde"]))
    if not result["bestanden"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
