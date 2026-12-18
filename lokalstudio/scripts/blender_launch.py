"""Locate Blender and share the processor. Standard library only, so every tool can import it."""
import os
from pathlib import Path
import shutil


def program(name, candidates):
    explicit = os.environ.get("LOKALSTUDIO_" + name.upper())
    for candidate in ([explicit] if explicit else [shutil.which(name), *candidates]):
        if candidate and Path(candidate).is_file():
            return str(Path(candidate).resolve())
    raise ValueError(f"Cannot find {name}. Set LOKALSTUDIO_{name.upper()} to the executable path.")


def blender():
    folders = os.environ.get("ProgramFiles")
    candidates = sorted((Path(folders) / "Blender Foundation").glob("Blender */blender.exe"),
                        reverse=True) if folders else []
    return program("blender", candidates)


def threads(workers=1):
    """Processor threads for one of several parallel Blender processes."""
    available = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    limit = os.environ.get("LOKALSTUDIO_THREADS")
    if limit:
        if not limit.strip().isdecimal() or int(limit) < 1:
            raise ValueError("Set LOKALSTUDIO_THREADS to a positive whole number.")
        available = min(available, int(limit))
    return max(1, available // workers)
