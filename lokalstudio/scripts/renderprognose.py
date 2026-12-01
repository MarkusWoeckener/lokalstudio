"""Estimate render time from representative frames per shot and optionally verify the full sequence."""

import argparse
from pathlib import Path
import tempfile
from studio import new_path, run_blender


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("szene", type=Path)
    p.add_argument("ausgabe")
    p.add_argument("--skala", type=int, default=100)
    p.add_argument("--je-einstellung", type=int, default=3)
    p.add_argument("--samples", type=int)
    p.add_argument("--nachmessen", action="store_true")
    a = p.parse_args()
    if not 1 <= a.skala <= 100 or a.je_einstellung < 1 or (a.samples is not None and a.samples < 1):
        p.error("Skala oder Probenzahl ungültig.")
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "messung"
        dest.mkdir()
        run_blender(
            "renderprognose_blender.py",
            [dest, a.skala, a.je_einstellung, a.samples or 0, int(a.nachmessen)],
            a.szene,
        )
        dest.rename(target)


if __name__ == "__main__":
    main()
