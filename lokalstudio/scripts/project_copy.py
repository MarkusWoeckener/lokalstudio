"""Prepare a project-local working copy of the bundled web or Godot example."""
import argparse
import shutil
import tempfile
from pathlib import Path


def prepare(kind, name):
    root = Path.cwd().resolve()
    skill = Path(__file__).resolve().parents[1]
    target = root / name
    if Path(name).name != name or name in ("", ".", "..") or root.is_relative_to(skill):
        raise ValueError("Choose a folder name in a project outside the installation.")
    marker = ".lokalstudio-example"
    entry = "index.html" if kind == "web" else "project.godot"
    if target.exists() or target.is_symlink():
        if (target.resolve() != target or not (target / marker).is_file()
                or (target / marker).read_bytes() != kind.encode("ascii")
                or not (target / entry).is_file()):
            raise ValueError(f"Unrecognized {target}. Choose a new working-copy folder name.")
    else:
        with tempfile.TemporaryDirectory(dir=root) as temporary:
            stage = Path(temporary) / kind
            shutil.copytree(skill / kind, stage)
            (stage / marker).write_bytes(kind.encode("ascii"))
            stage.rename(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("web", "game"))
    parser.add_argument("folder", nargs="?")
    args = parser.parse_args()
    try:
        print(prepare(args.kind, args.folder or args.kind))
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")
