"""Legacy German name of scene_tools.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("scene_tools.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from scene_tools import *  # noqa: F401,F403
