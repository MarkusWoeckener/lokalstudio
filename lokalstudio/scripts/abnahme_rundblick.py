"""Legacy German name of acceptance_orbit.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("acceptance_orbit.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from acceptance_orbit import *  # noqa: F401,F403
