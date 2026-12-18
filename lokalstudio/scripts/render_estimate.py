"""Estimate render time from representative frames per shot and optionally verify the full sequence."""

from cli_help import ArgumentParser
import os
from pathlib import Path
import tempfile
from studio import DEVICES, new_path, run_blender


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("szene", metavar="scene", type=Path)
    p.add_argument("ausgabe", metavar="output")
    p.add_argument("--scale", "--skala", dest="skala", type=int, default=100)
    p.add_argument("--per-shot", "--je-einstellung", dest="je_einstellung", type=int, default=3)
    p.add_argument("--samples", type=int)
    p.add_argument("--device", choices=DEVICES, help="Render device (default: auto)")
    p.add_argument("--remeasure", "--nachmessen", dest="nachmessen", action="store_true")
    a = p.parse_args()
    if not 1 <= a.skala <= 100 or a.je_einstellung < 1 or (a.samples is not None and a.samples < 1):
        p.error("Invalid scale or sample count.")
    if a.device:
        os.environ["LOKALSTUDIO_DEVICE"] = a.device
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "messung"
        dest.mkdir()
        run_blender(
            "render_estimate_blender.py",
            [dest, a.skala, a.je_einstellung, a.samples or 0, int(a.nachmessen)],
            a.szene,
        )
        dest.rename(target)


if __name__ == "__main__":
    main()
