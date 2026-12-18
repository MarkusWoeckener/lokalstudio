"""Install the unpacked Lokalstudio skill on Windows, macOS or Linux."""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path


PACKAGE = Path(__file__).resolve().parent
SOURCE = PACKAGE / "lokalstudio"


def default_target():
    return Path.home() / ".agents" / "skills" / "lokalstudio"


def verify(folder, manifest):
    for name, expected in manifest.items():
        path = folder / name
        if not path.is_file():
            raise ValueError(f"Missing file: {path}")
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"File contents do not match the package checksum: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     epilog="--destination and the German --ziel are legacy aliases of --target.")
    parser.add_argument("--target", "--destination", "--ziel", dest="target", metavar="DIRECTORY", type=Path,
                        default=default_target(), help="Full path to the skill installation directory")
    target = parser.parse_args().target.expanduser().resolve()
    manifest = json.loads((PACKAGE / "dateien.json").read_text(encoding="utf-8"))
    if target.is_relative_to(SOURCE) or SOURCE.is_relative_to(target):
        raise ValueError("Choose a target outside the package source. Neither directory may contain the other.")
    if target.exists():
        try:
            verify(target, manifest)
        except (OSError, ValueError) as error:
            raise ValueError(f"{error}\nThe existing installation was preserved. See INSTALL.md for upgrade instructions.") from error
        print(f"All package files are already installed and verified: {target}")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".lokalstudio-", dir=target.parent) as tmp:
        copy = Path(tmp) / "lokalstudio"
        shutil.copytree(SOURCE, copy)
        verify(copy, manifest)
        copy.rename(target)
    print(f"Installed and verified Lokalstudio: {target}")


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("Run the installer with Python 3.11 or newer.")
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
