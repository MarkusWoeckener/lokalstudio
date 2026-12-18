"""Locate Blender and share the processor. Standard library only, so every tool can import it."""
import os
from pathlib import Path
import re
import shutil
import sys


def program(name, candidates, search=True):
    explicit = os.environ.get("LOKALSTUDIO_" + name.upper())
    for candidate in ([explicit] if explicit else [shutil.which(name) if search else None, *candidates]):
        if candidate and Path(candidate).is_file():
            resolved = Path(candidate).resolve()
            # Snap links every command to one launcher that needs the name it was called by.
            return str(resolved if name in resolved.name.lower() else Path(candidate).absolute())
    raise ValueError(f"Cannot find {name}. Set LOKALSTUDIO_{name.upper()} to the executable path.")


def blender():
    locations = standard_locations(sys.platform, Path.home(), os.environ)
    found = shutil.which("blender")
    # An unpacked archive wins over a Snap or Flatpak on PATH, which may not read project folders.
    if found and not {"snap", "flatpak"} & set(Path(found).parts):
        locations.insert(0, Path(found))
    return program("blender", locations, search=False)


def standard_locations(system, home, environment, root=Path("/")):
    """Blender in the usual installation folders, newest version first in each group."""
    if system == "win32":
        programs = environment.get("ProgramFiles")
        groups = [(Path(programs) / "Blender Foundation", "Blender */blender.exe")] if programs else []
    elif system == "darwin":
        groups = [(folder, "Blender*.app/Contents/MacOS/Blender")
                  for folder in (root / "Applications", home / "Applications")]
    else:
        # Unpacked archives first: they can read every folder, unlike Snap and Flatpak.
        groups = [*((folder, "blender*/blender") for folder in (root / "opt", home, home / "Applications",
                                                               home / ".local/opt", root / "usr/local")),
                  (root / "usr/bin", "blender"), (root / "snap/bin", "blender"),
                  (root / "var/lib/flatpak/exports/bin", "org.blender.Blender"),
                  (home / ".local/share/flatpak/exports/bin", "org.blender.Blender")]

    def version(path):
        return [int(part) for part in re.findall(r"\d+", str(path))]

    return [path for folder, pattern in groups for path in sorted(folder.glob(pattern), key=version, reverse=True)]


def threads(workers=1):
    """Processor threads for one of several parallel Blender processes."""
    available = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    limit = os.environ.get("LOKALSTUDIO_THREADS")
    if limit:
        if not limit.strip().isdecimal() or int(limit) < 1:
            raise ValueError("Set LOKALSTUDIO_THREADS to a positive whole number.")
        available = min(available, int(limit))
    return max(1, available // workers)
