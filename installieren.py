"""Legacy alias for install.py, kept for older scripts and prompts."""
from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("install.py")), run_name="__main__")
