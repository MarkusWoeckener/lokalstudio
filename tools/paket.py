"""Build a Lokalstudio installation ZIP from version-controlled files."""
import argparse
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
from changelog import changelog

ROOT = Path(__file__).resolve().parents[1]
GUIDES = {"README.md", "WERKZEUGE.md", "TOOLS.md", "ANLEITUNG.md", "USER-GUIDE.md",
          "INSTALLATION.md", "INSTALL.md", "INSTALLATIONSPROMPT.txt", "INSTALL-PROMPT.txt",
          "installieren.py", "install.py"}


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog="German option names are legacy aliases.")
    parser.add_argument("--output", "--ausgabe", dest="ausgabe", metavar="OUTPUT", type=Path, required=True)
    parser.add_argument("--changelog", type=Path, help="English release notes headed '# Changelog'")
    args = parser.parse_args()
    target = args.ausgabe.resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    if not GUIDES.issubset(paths) or "lokalstudio/SKILL.md" not in paths:
        parser.error("Package sources are missing from the Git index.")
    notes = args.changelog.read_text(encoding="utf-8") if args.changelog else changelog("HEAD", latest_only=True)
    if notes.splitlines()[:1] != ["# Changelog"]:
        parser.error("English release notes must start with '# Changelog'.")
    manifest = {}
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        with ZipFile(staged, "w", ZIP_DEFLATED, compresslevel=1) as archive:
            for name in sorted(paths):
                if name not in GUIDES and not name.startswith("lokalstudio/"):
                    continue
                content = (ROOT / name).read_bytes()
                archive.writestr(name, content)
                if name.startswith("lokalstudio/"):
                    manifest[name.removeprefix("lokalstudio/")] = hashlib.sha256(content).hexdigest()
            archive.writestr("dateien.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            archive.writestr("CHANGELOG.md", notes)
        with ZipFile(staged) as archive:
            if archive.testzip() is not None:
                raise ValueError("Could not read the ZIP file.")
        staged.replace(target)
    print(f"{len(manifest)} skill files in {target.name}")


if __name__ == "__main__":
    main()
