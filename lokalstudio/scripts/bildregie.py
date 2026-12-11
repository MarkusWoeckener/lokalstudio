"""Legacy German name of image_direction.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("image_direction.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from image_direction import *  # noqa: F401,F403
