"""Offline Foley library, stem mix, onset grid and edit-point search. Times in seconds."""

from cli_help import ArgumentParser
import json
import math
from pathlib import Path
import tempfile
import sys
import numpy as np
from scipy.io import wavfile
from scipy import signal
from plan_fields import rename_fields
from studio import new_path

RATE = 48000
RECIPES = {
    "holz": ("Schritt Klopfen Tür", "impuls", 0.32),
    "metall": ("Treffer Ring Glocke", "resonanz", 1.0),
    "stoff": ("Kleidung Streifen", "rascheln", 0.55),
    "wind": ("Luft Böe", "rauschen", 1.4),
    "motor": ("Vorbeifahrt Antrieb", "gleiten", 1.25),
    "puls": ("Takt Musik", "beat", 0.22),
}


def save(p, samples):
    wavfile.write(p, RATE, np.rint(np.clip(samples, -1, 1) * 32767).astype("<i2"))


def load(p):
    rate, x = wavfile.read(p)
    if x.dtype.kind == "u":
        x = (x.astype(float) - 128) / 128
    elif x.dtype.kind == "i":
        x = x.astype(float) / (2 ** (8 * x.dtype.itemsize - 1))
    if rate != RATE:
        d = math.gcd(rate, RATE)
        x = signal.resample_poly(x, RATE // d, rate // d, axis=0)
    return x


def recipe(name, seed):
    rng = np.random.default_rng(seed)
    tags, kind, duration = RECIPES[name]
    t = np.arange(int(RATE * duration)) / RATE
    f = rng.uniform(0.9, 1.1)
    noise = rng.standard_normal(len(t))
    env = np.minimum(1, t / 0.004) * np.minimum(1, (duration - t) / 0.026)
    if name in ("holz", "metall"):
        modes = (
            [(210, 1, 13), (606, 0.42, 20), (970, 0.14, 33)]
            if name == "holz"
            else [(445, 1, 3), (1190, 0.6, 4), (1941, 0.31, 6)]
        )
        x = sum(
            a * np.sin(2 * np.pi * hz * f * t) * np.exp(-k * t) for hz, a, k in modes
        ) + noise * 0.43 * np.exp(-90 * t)
    elif name in ("wind", "stoff"):
        x = signal.sosfilt(
            signal.butter(
                3,
                1100 if name == "wind" else [1300, 6900],
                fs=RATE,
                btype="lowpass" if name == "wind" else "bandpass",
                output="sos",
            ),
            noise,
        )
        x *= np.sin(np.pi * t / duration) ** 2 * (0.75 + 0.25 * np.sin(2 * np.pi * f * 7 * t))
    elif name == "motor":
        x = (
            signal.chirp(t, 330 * f, duration, 100 * f, method="logarithmic")
            * np.sin(np.pi * t / duration) ** 2
        )
    else:
        x = np.sin(2 * np.pi * (56 * t + 7 * (1 - np.exp(-30 * t)))) * np.exp(
            -18 * t
        ) + noise * 0.12 * np.exp(-95 * t)
    x *= env
    return 0.76 * x / max(abs(x).max(), 1e-9)


def bank(out):
    entries = []
    for name, (tags, typ, duration) in RECIPES.items():
        for take in (1, 2):
            fn = f"{name}-{take}.wav"
            save(out / fn, recipe(name, 130 + take))
            entries.append(
                dict(
                    datei=fn,
                    material=name,
                    ereignis=tags,
                    take=take,
                    art=typ,
                    sekunden=duration,
                    quelle="Lokalstudio, lokal synthetisiert",
                    rezept=name,
                    seed=130 + take,
                )
            )
    (out / "bank.json").write_text(json.dumps(entries, ensure_ascii=False, indent=2), "utf8")


def mix(plan, out, *, mix_name="mischung"):
    spec = json.loads(plan.read_text("utf-8-sig"))
    spec = rename_fields(spec, {"duration": "dauer"})
    frames = round(RATE * spec["dauer"])
    stems = {}
    events = []
    sourcefiles = set()
    warnings = []
    for c in spec["cues"]:
        c = rename_fields(c, {"file": "datei", "track": "spur", "start": "bei",
                              "end_pan": "pan_ende", "distance_m": "meter"})
        src = (plan.parent / c["datei"]).resolve(strict=True)
        x = load(src)
        if x.ndim > 1:
            x = x.mean(axis=1)
        offset = round(RATE * c["bei"])
        if offset < 0 or offset >= frames:
            raise ValueError("Cue outside the film")
        excess = len(x) - (frames - offset)
        if excess > 0:
            warnings.append(
                dict(
                    datei=src.name,
                    spur=c["spur"],
                    bei_s=offset / RATE,
                    gekuerzte_samples=excess,
                    gekuerzt_s=excess / RATE,
                )
            )
            print(
                f"Warning: {src.name} on track {c['spur']} was trimmed by {excess / RATE:.4f} s at the end of the film.",
                file=sys.stderr,
            )
        x = x[: frames - offset]
        pan = np.linspace(c.get("pan", 0), c.get("pan_ende", c.get("pan", 0)), len(x))
        if np.any(abs(pan) > 1) or c.get("meter", 1) <= 0:
            raise ValueError("Invalid stereo position or distance.")
        theta = np.pi * (pan + 1) / 4
        v = 10 ** (c.get("db", 0) / 20) / max(1, c.get("meter", 1))
        stem = c["spur"]
        if (
            not stem.isidentifier()
            or stem.casefold() == mix_name
            or any(k != stem and k.casefold() == stem.casefold() for k in stems)
        ):
            raise ValueError(f"Use a unique track name other than '{mix_name}'.")
        if stem not in stems:
            stems[stem] = np.zeros((frames, 2))
        stems[stem][offset : offset + len(x)] += np.column_stack([np.cos(theta) * x, np.sin(theta) * x]) * v
        events.append(dict(spur=stem, datei=src.name, bei=offset / RATE, ende=(offset + len(x)) / RATE))
        sourcefiles.add(str(src))
    if not stems:
        raise ValueError("The cue list is empty.")
    total = sum(stems.values())
    gain = min(1, 0.95 / max(np.max(abs(total)), max(np.max(abs(x)) for x in stems.values()), 1e-9))
    analysis = {}
    for name, x in stems.items():
        rms = np.sqrt(np.mean(x * x, axis=1))
        activity = rms > 0.003
        rival = total - x

        def power(v):
            return np.mean(v[activity] ** 2) if activity.any() else 0

        ratio = 10 * math.log10((power(x) + 1e-12) / (power(rival) + 1e-12))
        analysis[name] = dict(
            aktiv_s=round(activity.sum() / RATE, 3),
            stumm=not bool(activity.any()),
            peak_dbfs=round(20 * np.log10(max(1e-9, np.max(abs(x)) * gain)), 2),
            ueberdeckung_s=round(np.sum(activity & (np.max(abs(rival), axis=1) > 0.003)) / RATE, 3),
            signal_zu_rest_db=round(ratio, 1),
        )
        save(out / (name + ".wav"), x * gain)
    save(out / (mix_name + ".wav"), total * gain)
    (out / "tracks.json").write_text(
        json.dumps(
            dict(
                quellen=sorted(sourcefiles),
                cues=events,
                spuren=analysis,
                gemeinsamer_faktor=gain,
                warnungen=warnings,
            ),
            indent=2,
        ),
        "utf8",
    )


def beats(path, cuts, bpb):
    if bpb < 1:
        raise ValueError("Invalid time signature")
    x = load(path)
    if x.ndim == 2:
        x = x.mean(axis=1)
    hop = 240
    n = len(x) // hop
    energy = np.sqrt(np.mean(x[: n * hop].reshape(-1, hop) ** 2, axis=1))
    delta = np.maximum(0, np.diff(energy, prepend=0))
    if len(delta) < 3 or delta.max() < 1e-6:
        raise ValueError("No analyzable signal")
    peaks = (
        signal.find_peaks(
            np.r_[0, delta, 0], distance=round(0.14 * RATE / hop), prominence=delta.max() * 0.08
        )[0]
        - 1
    )
    times = peaks * hop / RATE
    if len(times) < 4:
        raise ValueError("Fewer than four measurable onsets.")
    beats = np.diff(times)
    period = float(np.median(beats))
    plausible = beats[(beats > 0.7 * period) & (beats < 1.3 * period)]
    period = float(np.median(plausible))
    phase = float(times[0])
    grid = np.arange(phase, len(x) / RATE, period)
    bars = grid[::bpb]
    return dict(
        bpm=round(60 / period, 2),
        phase_s=phase,
        gemessene_anschlaege=times.tolist(),
        rasterfehler_median_s=float(np.median([abs(grid - t).min() for t in times])),
        taktanfang_angenommen_s=bars.tolist(),
        schnittvorschlaege=[
            dict(
                soll=c,
                beat=float(grid[np.argmin(abs(grid - c))]),
                takt=float(bars[np.argmin(abs(bars - c))]),
            )
            for c in cuts
        ],
    )


def arrange(path, sections, dest, beats_per_bar, downbeat, fade_ms, tempo):
    """Select and reorder inclusive bar ranges from one recording using measured onsets."""
    if fade_ms < 0 or fade_ms > 100:
        raise ValueError("Specify an edge fade from 0 to 100 ms.")
    track = load(path)
    grid = beats(path, [], beats_per_bar)
    onsets = np.asarray(grid["gemessene_anschlaege"])
    bpm = grid["bpm"]
    if tempo is not None:
        if not 10 <= tempo <= 400:
            raise ValueError("Specify a tempo from 10 to 400 BPM.")
        bpm = tempo
    elif bpm > 200:
        # Closely spaced drum strokes are commonly subdivisions of the intended beat.
        while bpm > 200:
            bpm /= 2
    period = 60 / bpm
    tolerance = min(period * 0.18, 0.09)
    origin = onsets[0] if downbeat is None else onsets[np.argmin(abs(onsets - downbeat))]
    if downbeat is not None and abs(origin - downbeat) > tolerance:
        raise ValueError("No measured onset near the specified downbeat.")

    def boundary(bar, allow_end=False):
        expected = origin + (bar - 1) * beats_per_bar * period
        actual = float(onsets[np.argmin(abs(onsets - expected))])
        if abs(actual - expected) <= tolerance:
            return round(actual * RATE), "Anschlag"
        if allow_end and abs(expected - len(track) / RATE) <= tolerance:
            return len(track), "Dateiende am Raster"
        raise ValueError(f"No confirmed boundary for bar {bar} at {expected:.3f} s.")

    result, edits, position = [], [], 0
    for section in sections:
        a, b = map(int, section.split(":"))
        if a < 1 or b < a:
            raise ValueError("Specify sections as first:last bar, starting at 1.")
        begin, source_begin = boundary(a)
        end, source_end = boundary(b + 1, allow_end=True)
        piece = track[begin:end].astype(float, copy=True)
        fade = min(round(fade_ms / 1000 * RATE), len(piece) // 2)
        if fade:
            ramp = np.linspace(0.0, 1.0, fade)
            if piece.ndim == 2:
                ramp = ramp[:, None]
            piece[:fade] *= ramp
            piece[-fade:] *= ramp[::-1]
        edits.append(
            dict(
                takte=[a, b],
                quelle_samples=[begin, end],
                film_samples=[position, position + len(piece)],
                startbeleg=source_begin,
                endbeleg=source_end,
            )
        )
        position += len(piece)
        result.append(piece)
    save(dest / "arrangement.wav", np.concatenate(result))
    report = dict(
        quelle=path.name,
        rate=RATE,
        bpm=bpm,
        tempo_vorgegeben=tempo is not None,
        schlaege_pro_takt=beats_per_bar,
        erste_eins_s=float(origin),
        randblende_ms=fade_ms,
        abschnitte=edits,
        dauer_s=position / RATE,
    )
    (dest / "cut.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf8")
    print(json.dumps(report, ensure_ascii=False))


def main():
    p = ArgumentParser(description=__doc__)
    s = p.add_subparsers(dest="cmd", required=True)
    b = s.add_parser("bank")
    b.add_argument("ausgabe", metavar="output")
    f = s.add_parser("search", aliases=["suche"])
    f.set_defaults(cmd="suche")
    f.add_argument("bank", type=Path)
    f.add_argument("wort", metavar="word")
    m = s.add_parser("mix", aliases=["mischen"])
    m.add_argument("plan", type=Path)
    m.add_argument("ausgabe", metavar="output")
    g = s.add_parser("beats", aliases=["takte"])
    g.set_defaults(cmd="takte")
    g.add_argument("wav", type=Path)
    g.add_argument("--cut", "--schnitt", dest="schnitt", type=float, nargs="*", default=[])
    g.add_argument("--beats-per-bar", "--schlaege", dest="schlaege", type=int, default=4)
    edit = s.add_parser("excerpt", aliases=["ausschnitt"])
    edit.set_defaults(cmd="ausschnitt")
    edit.add_argument("wav", type=Path)
    edit.add_argument("ausgabe", metavar="output")
    edit.add_argument("--duration", "--dauer", dest="dauer", required=True, type=float)
    edit.add_argument("--cut", "--schnitt", dest="schnitt", required=True, nargs="+", type=float)
    arr = s.add_parser(
        "arrangement", help="Cut music sections at bar boundaries in the requested order"
    )
    arr.add_argument("wav", type=Path)
    arr.add_argument("ausgabe", metavar="output")
    arr.add_argument("--bars", "--takte", dest="takte", nargs="+", required=True, metavar="FIRST:LAST")
    arr.add_argument("--beats-per-bar", "--schlaege", dest="schlaege", type=int, default=4)
    arr.add_argument("--downbeat", "--eins", dest="eins", type=float, help="Time in seconds of the first downbeat to count")
    arr.add_argument(
        "--bpm",
        type=float,
        help="Tempo for an ambiguous beat. Cut boundaries are checked against detected onsets.",
    )
    arr.add_argument("--edge-fade-ms", "--randblende-ms", dest="randblende_ms", type=float, default=4)
    online = s.add_parser("search-sources", aliases=["quellensuche"], help="Search Wikimedia Commons for freely licensed audio recordings")
    online.set_defaults(cmd="quellensuche")
    online.add_argument("suchtext", metavar="query")
    online.add_argument("--count", "--anzahl", dest="anzahl", type=int, default=10)
    imp = s.add_parser(
        "import-source", aliases=["quelle-laden"], help="Save the original and WAV locally with verified source details"
    )
    imp.set_defaults(cmd="quelle-laden")
    imp.add_argument("pageid", type=int)
    imp.add_argument("ausgabe", metavar="output")
    speech = s.add_parser("speech", aliases=["sprache"])
    speech.set_defaults(cmd="sprache")
    speech.add_argument("sauber", metavar="clean", type=Path)
    speech.add_argument("mischung", metavar="mix", type=Path)
    a = p.parse_args()
    if a.cmd == "quellensuche":
        from audio_sources import search

        print(json.dumps(search(a.suchtext, a.anzahl), ensure_ascii=True, indent=2))
    elif a.cmd == "sprache":
        sys.path.insert(
            0, str(Path(__file__).resolve().parent / "vendor/pystoi-0.4.1-py2.py3-none-any.whl")
        )
        from pystoi import stoi

        x, y = [load(v) for v in (a.sauber, a.mischung)]
        x = x.mean(axis=1) if x.ndim == 2 else x
        y = y.mean(axis=1) if y.ndim == 2 else y
        if len(x) != len(y) or len(x) < RATE or np.max(np.abs(x)) < 0.001:
            raise ValueError(
                "Provide time-aligned speech reference and mix of equal duration, at least one second long."
            )
        print(json.dumps(dict(stoi=float(stoi(x, y, RATE)), sekunden=len(x) / RATE)))
    elif a.cmd == "suche":
        root = a.bank.resolve(strict=True)
        word = a.wort.casefold()
        if (root / "bank.json").exists():
            for row in json.loads((root / "bank.json").read_text("utf8")):
                if word in (row["material"] + " " + row["ereignis"]).casefold():
                    print(a.bank / row["datei"])
        for manifest in sorted([*root.rglob("source.json"), *root.rglob("quelle.json")]):
            row = json.loads(manifest.read_text("utf8"))
            if word in " ".join(str(row.get(k, "")) for k in ("titel", "urheber", "lizenz")).casefold():
                print(manifest.parent / row["datei"])
    elif a.cmd == "takte":
        print(json.dumps(beats(a.wav, a.schnitt, a.schlaege)))
    elif a.cmd == "ausschnitt":
        x = load(a.wav)
        length = round(a.dauer * RATE)
        edges = np.asarray(a.schnitt)
        if length <= 0 or length > len(x) or np.any(edges < 0) or np.any(edges > a.dauer):
            raise ValueError("Check cut times and duration.")
        times = np.array(beats(a.wav, [], 4)["gemessene_anschlaege"])
        offsets = sorted(
            {
                0,
                *[
                    round((t - edge) * RATE)
                    for t in times
                    for edge in edges
                    if 0 <= (t - edge) * RATE <= len(x) - length
                ],
            }
        )
        choices = []
        for offset in offsets:
            inside = times[(times >= offset / RATE) & (times < (offset + length) / RATE)] - offset / RATE
            if len(inside):
                choices.append((float(np.mean(np.min(abs(edges[:, None] - inside), axis=1))), offset))
        if not choices:
            raise ValueError("No excerpt contains measured onsets.")
        cost, start = min(choices)
        save(new_path(a.ausgabe), x[start : start + length])
        print(json.dumps(dict(varianten=len(choices), start_s=start / RATE, schnittfehler_mittel_s=cost)))
    else:
        target = new_path(a.ausgabe)
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / "ton"
            stage.mkdir()
            if a.cmd == "bank":
                bank(stage)
            elif a.cmd == "quelle-laden":
                from audio_sources import download

                row = download(a.pageid, stage)
                print(f"{row['titel']} · {row['lizenz']} · {row['quelle']}")
            elif a.cmd == "arrangement":
                arrange(a.wav, a.takte, stage, a.schlaege, a.eins, a.randblende_ms, a.bpm)
            else:
                mix(a.plan, stage, mix_name="mix" if a.cmd == "mix" else "mischung")
            stage.rename(target)


if __name__ == "__main__":
    main()
