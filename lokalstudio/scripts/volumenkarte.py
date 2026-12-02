"""Bake a far atmosphere for one fixed camera into a packed, alpha-composited EXR layer."""

import argparse
from pathlib import Path
import tempfile
from studio import new_path, run_blender


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("szene", type=Path)
    p.add_argument("ausgabe")
    p.add_argument("--objekt", required=True, action="append")
    p.add_argument("--tiefe", type=float, required=True)
    p.add_argument("--bild", type=int, default=1)
    p.add_argument("--skala", type=int, default=100)
    a = p.parse_args()
    if a.tiefe <= 0 or not 1 <= a.skala <= 100:
        p.error("Choose a positive depth and a scale from 1 to 100.")
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "karte"
        stage.mkdir()
        run_blender("volumenkarte_blender.py", [stage, a.tiefe, a.bild, a.skala, *a.objekt], a.szene)
        stage.rename(target)


if __name__ == "__main__":
    main()
