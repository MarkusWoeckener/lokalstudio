"""Legacy German name of photo_edge.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("photo_edge.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from photo_edge import *  # noqa: F401,F403
