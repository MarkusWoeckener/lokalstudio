"""Legacy German name of studio_rounds.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("studio_rounds.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from studio_rounds import *  # noqa: F401,F403
