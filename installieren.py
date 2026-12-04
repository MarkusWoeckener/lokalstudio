"""Install the unpacked Lokalstudio skill on Windows."""
import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path


PAKET = Path(__file__).resolve().parent
QUELLE = PAKET / "lokalstudio"


def standardziel():
    return Path.home() / ".agents" / "skills" / "lokalstudio"


def pruefen(ordner, manifest):
    for name, erwartet in manifest.items():
        datei = ordner / name
        if not datei.is_file():
            raise ValueError(f"Missing file: {datei}")
        with datei.open("rb") as quelle:
            if hashlib.file_digest(quelle, "sha256").hexdigest() != erwartet:
                raise ValueError(f"File contents do not match the package checksum: {datei}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="German option names are legacy aliases.")
    parser.add_argument("--destination", "--ziel", dest="ziel", metavar="DIRECTORY", type=Path, default=standardziel(),
                        help="Full path to the skill installation directory")
    ziel = parser.parse_args().ziel.expanduser().resolve()
    manifest = json.loads((PAKET / "dateien.json").read_text(encoding="utf-8"))
    if ziel.is_relative_to(QUELLE) or QUELLE.is_relative_to(ziel):
        raise ValueError("Choose a destination outside the package source. Neither directory may contain the other.")
    if ziel.exists():
        try:
            pruefen(ziel, manifest)
        except (OSError, ValueError) as fehler:
            raise ValueError(f"{fehler}\nThe existing installation was preserved. See INSTALL.md for upgrade instructions.") from fehler
        print(f"All package files are already installed and verified: {ziel}")
        return
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".lokalstudio-", dir=ziel.parent) as tmp:
        kopie = Path(tmp) / "lokalstudio"
        shutil.copytree(QUELLE, kopie)
        pruefen(kopie, manifest)
        kopie.rename(ziel)
    print(f"Installed and verified Lokalstudio: {ziel}")


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("Run the installer with Python 3.11 or newer.")
    try:
        main()
    except (OSError, ValueError) as fehler:
        sys.exit(str(fehler))
