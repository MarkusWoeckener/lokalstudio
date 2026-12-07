"""Install the unpacked Lokalstudio package."""
from pathlib import Path
import runpy


if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).with_name("installieren.py")), run_name="__main__")
