"""Legacy German name of profile_path.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("profile_path.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from profile_path import *  # noqa: F401,F403
