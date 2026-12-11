"""Legacy German name of film_check.py, kept so existing commands keep working."""
import runpy
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.argv[0] = str(Path(__file__).with_name("film_check.py"))
    runpy.run_path(sys.argv[0], run_name="__main__")
else:
    from film_check import *  # noqa: F401,F403
