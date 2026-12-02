"""Choose a look before creating a shot list, plan lens and focus settings or measure a reveal."""

import argparse
import json
import math
import random
import tempfile
from pathlib import Path

from studio import digest, new_path, run_blender

CARDS = Path(__file__).resolve().parents[1] / "templates/atelier/lookkarten.json"


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")


def draw(args):
    cards = json.loads(args.karten.read_text("utf-8-sig"))
    ids = [c["id"] for c in cards]
    if len(set(ids)) != len(ids) or set(args.ohne + (args.auswahl or [])) - set(ids):
        raise ValueError("Use known card names that are unique in the catalog.")
    options = [
        c for c in cards if c["id"] not in args.ohne and (not args.auswahl or c["id"] in args.auswahl)
    ]
    if not options:
        raise ValueError("No matching look card remains.")
    return random.Random(args.los).choice(options)


def reveal(args, stage):
    import numpy as np
    from PIL import Image

    if sorted(set(args.frames)) != args.frames or len(args.frames) < 2:
        raise ValueError("Provide at least two frame numbers in ascending order.")
    if not 0 <= args.min_zuwachs <= 1:
        raise ValueError("min-zuwachs must be between 0 and 1.")
    rows = []
    for frame in args.frames:
        entry = dict(frame=frame, objekte=args.motiv, ebene=args.ebene, kamera=args.kamera, faktor=1)
        folder = stage / f"bild-{frame}"
        folder.mkdir()
        save(folder / "messung.json", dict(entry, deckungsprobe=True))
        run_blender("fotomaske_blender.py", [folder], args.szene)
        counts = []
        for name in ("maske", "ohne_verdeckung"):
            with Image.open(folder / (name + ".png")) as im:
                counts.append(int((np.asarray(im.convert("L")) >= 128).sum()))
        visible, isolated = counts
        rows.append(
            dict(
                frame=frame,
                sichtbar_px=visible,
                freigestellt_px=isolated,
                sichtanteil=visible / isolated if isolated else None,
            )
        )
    measurable = all(r["sichtanteil"] is not None for r in rows)
    change = rows[-1]["sichtanteil"] - rows[0]["sichtanteil"] if measurable else None
    return dict(
        bilder=rows,
        zuwachs=change,
        min_zuwachs=args.min_zuwachs,
        bestanden=measurable and change >= args.min_zuwachs,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    look = sub.add_parser("lookwahl")
    look.add_argument("--karten", type=Path, default=CARDS)
    look.add_argument("--los", type=int, default=0)
    look.add_argument("--auswahl", action="append")
    look.add_argument("--ohne", action="append", default=[])
    opt = sub.add_parser("optik")
    opt.add_argument("--bildbreite", type=float, required=True, help="Subject width as a fraction of the frame")
    opt.add_argument(
        "--unschaerfe-px", type=float, default=1, help="Maximum geometric circle of confusion"
    )
    opt.add_argument("--frame", type=int)
    gate = sub.add_parser("enthuellung")
    gate.add_argument("--frames", nargs="+", type=int, required=True)
    gate.add_argument("--min-zuwachs", type=float, required=True)
    gate.add_argument("--ebene")
    for c in (opt, gate):
        c.add_argument("--kamera")
    for c in (look, opt, gate):
        c.add_argument("ziel")
        c.add_argument("--szene", type=Path, required=(c is not look))
        c.add_argument("--motiv", action="append", required=(c is not look))
    a = p.parse_args()
    if a.cmd == "lookwahl" and bool(a.szene) != bool(a.motiv):
        p.error("Provide both the scene and subject to apply the look card.")
    if a.cmd == "optik" and not (
        0 < a.bildbreite <= 1 and math.isfinite(a.unschaerfe_px) and a.unschaerfe_px > 0
    ):
        p.error("Choose a target width greater than 0 and at most 1, and a positive pixel tolerance.")
    target = new_path(a.ziel)
    with tempfile.TemporaryDirectory(dir=target.parent) as t:
        stage = Path(t) / "entwurf"
        stage.mkdir()
        report = {"modus": a.cmd}
        if a.szene:
            report.update(szene=str(a.szene.resolve()), szene_sha256=digest(a.szene), objekte=a.motiv)
        if a.cmd == "enthuellung":
            report.update(reveal(a, stage))
        else:
            if a.cmd == "lookwahl":
                report.update(karte=draw(a), los=a.los, karten_sha256=digest(a.karten))
            else:
                report.update(
                    kamera=a.kamera, frame=a.frame, bildbreite=a.bildbreite, unschaerfe_px=a.unschaerfe_px
                )
            save(stage / "entwurf.json", report)
            if a.szene:
                run_blender("bildentwurf_blender.py", [stage], a.szene)
                report = json.loads((stage / "entwurf.json").read_text("utf8"))
        save(stage / "entwurf.json", report)
        stage.rename(target)
    print(str(target / "entwurf.json"))
    return 2 if report.get("bestanden") is False else 0


if __name__ == "__main__":
    raise SystemExit(main())
