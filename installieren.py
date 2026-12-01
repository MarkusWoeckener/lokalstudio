"""Installiert den entpackten Lokalstudio-Skill unter Windows."""
import argparse
import hashlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path


PAKET = Path(__file__).resolve().parent
QUELLE = PAKET / "lokalstudio"


def standardziel():
    bisher = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "skills" / "lokalstudio"
    if bisher.exists():
        return bisher
    return Path.home() / ".agents" / "skills" / "lokalstudio"


def pruefen(ordner, manifest):
    for name, erwartet in manifest.items():
        datei = ordner / name
        if not datei.is_file():
            raise ValueError(f"Datei fehlt: {datei}")
        with datei.open("rb") as quelle:
            if hashlib.file_digest(quelle, "sha256").hexdigest() != erwartet:
                raise ValueError(f"Abweichender Inhalt: {datei}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ziel", type=Path, default=standardziel(),
                        help="Vollständiger Zielordner für den Skill")
    ziel = parser.parse_args().ziel.expanduser().resolve()
    manifest = json.loads((PAKET / "dateien.json").read_text(encoding="utf-8"))
    if ziel.is_relative_to(QUELLE) or QUELLE.is_relative_to(ziel):
        raise ValueError("Bitte einen Zielordner außerhalb der Paketquelle wählen.")
    if ziel.exists():
        try:
            pruefen(ziel, manifest)
        except (OSError, ValueError) as fehler:
            raise ValueError(f"{fehler}\nVorhandenes Ziel bleibt erhalten. Siehe INSTALLATION.md.") from fehler
        print(f"Alle Paketdateien sind bereits installiert: {ziel}")
        return
    ziel.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".lokalstudio-", dir=ziel.parent) as tmp:
        kopie = Path(tmp) / "lokalstudio"
        shutil.copytree(QUELLE, kopie)
        pruefen(kopie, manifest)
        kopie.rename(ziel)
    print(f"Lokalstudio installiert und geprüft: {ziel}")


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit("Bitte Python 3.11 oder neuer verwenden.")
    try:
        main()
    except (OSError, ValueError) as fehler:
        sys.exit(str(fehler))
