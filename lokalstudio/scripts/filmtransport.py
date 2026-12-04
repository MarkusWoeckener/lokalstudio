"""Pack and verify a self-contained local production directory for another renderer."""

from cli_help import ArgumentParser
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from studio import new_path

INDEX = "Lokalstudio-Dateiliste.json"


def checksum(f):
    return hashlib.file_digest(f, "sha256").hexdigest()


def pack(folder, target):
    source = folder.resolve(strict=True)
    if target.is_relative_to(source):
        raise ValueError("Write the package outside the film directory.")
    files = sorted(p for p in source.rglob("*") if p.is_file())
    if not files or (source / INDEX).exists():
        raise ValueError("The production is empty or uses a reserved index name.")
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        path = Path(tmp) / "film.zip"
        index = {}
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in files:
                if f.is_symlink() or not f.resolve().is_relative_to(source):
                    raise ValueError("External reference: " + str(f))
                key = f.relative_to(source).as_posix()
                with f.open("rb") as src, z.open(key, "w", force_zip64=True) as dest:
                    digest = hashlib.sha256()
                    while buf := src.read(1024 * 1024):
                        digest.update(buf)
                        dest.write(buf)
                index[key] = digest.hexdigest()
            z.writestr(INDEX, json.dumps(index, indent=2))
        path.rename(target)


def unpack(path, target):
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp, zipfile.ZipFile(path) as z:
        root = Path(tmp) / "film"
        root.mkdir()
        index = json.loads(z.read(INDEX))
        names = z.namelist()
        if len(set(n.casefold() for n in names)) != len(names) or set(names) != set(index) | {INDEX}:
            raise ValueError("Package contents differ from the index.")
        for key, h in index.items():
            dest = (root / key).resolve()
            if not dest.is_relative_to(root) or any(
                not p or p in (".", "..") or ":" in p or "\\" in p for p in key.split("/")
            ):
                raise ValueError("Invalid file path.")
            dest.parent.mkdir(parents=True, exist_ok=True)
            with z.open(key) as src, dest.open("xb") as f:
                shutil.copyfileobj(src, f)
            with dest.open("rb") as f:
                if checksum(f) != h:
                    raise ValueError("Checksum mismatch: " + key)
        root.rename(target)


def main():
    p = ArgumentParser(description=__doc__)
    aliases = {'pack': 'packen', 'unpack': 'auspacken'}
    p.add_argument("aktion", metavar="action", choices=["packen", "auspacken"] + list(aliases))
    p.add_argument("quelle", metavar="source", type=Path)
    p.add_argument("ziel", metavar="destination")
    a = p.parse_args()
    a.aktion = aliases.get(a.aktion, a.aktion)
    target = new_path(a.ziel)
    (pack if a.aktion == "packen" else unpack)(a.quelle, target)


if __name__ == "__main__":
    main()
