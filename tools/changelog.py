"""Generate English release notes without assuming a language for Git subjects."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8")


def entry(commit):
    notes = git("show", "-s", "--format=%(trailers:key=Changelog-en,valueonly,unfold)", commit)
    summaries = [line.strip() for line in notes.splitlines() if line.strip()]
    if not summaries:
        paths = git("diff-tree", "--no-commit-id", "--root", "--diff-merges=first-parent",
                    "--no-renames", "-r", "--name-status", "-z", commit).split("\0")
        verbs = {"A": "Added", "D": "Removed", "M": "Updated", "T": "Changed file type for"}
        for code, verb in verbs.items():
            names = [p for status, p in zip(paths[::2], paths[1::2]) if status == code]
            if names:
                examples = ", ".join(f"`{name}`" for name in names[:3])
                remaining = len(names) - 3
                if remaining > 0:
                    examples += f" and {remaining} more"
                summaries.append(f"{verb} {examples}.")
    short = git("rev-parse", "--short", commit).strip()
    return [f"- {summary} ({short})" for summary in summaries or ["Recorded a commit with no file changes."]]


def changelog(revision, title=None, *, latest_only=False):
    options = ["-1"] if latest_only else ["--reverse"]
    commits = git("rev-list", *options, revision).splitlines()
    lines = ["# Changelog", ""]
    if title:
        lines.extend([f"## {title}", ""])
    for commit in commits:
        lines.extend(entry(commit))
    lines.extend([
        "", "## Windows quick start", "",
        "Use Python 3.11 or newer with Pillow for image comparison, Blender for the example frame, "
        "and a WebGL-capable browser for the GLB viewer. Follow INSTALL.md in the extracted ZIP.",
        "",
        "The Windows beta check installed the ZIP, compared identical images, rendered a 320 × 180 "
        "arch frame in Blender and loaded its GLB in Edge. "
        "[Tested package and results](https://github.com/MarkusWoeckener/lokalstudio/issues/6). "
        "The viewer needs local HTTP and a self-contained GLB without Draco, "
        "Meshopt or KTX2 compression. The example scene includes German object and material names.",
    ])
    return "\n".join(lines) + "\n"
