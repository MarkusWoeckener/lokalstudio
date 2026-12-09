"""Generate English release notes without assuming a language for Git subjects.

Each pull request merged into the first-parent history becomes one entry: its
title, a link and the summary from the first paragraph of its description.
A `Changelog-en:` line in the description replaces that paragraph. Commits made
directly on the branch use their `Changelog-en:` trailers, or list their files.
"""
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = os.environ.get("GITHUB_REPOSITORY", "MarkusWoeckener/lokalstudio")
MERGE = re.compile(r"^Merge pull request #(\d+)(?: from \S+|: (.+))$")
SQUASH = re.compile(r"\(#(\d+)\)$")
# Paragraphs that carry no summary: closing keywords, attribution and HTML comments.
LIST = re.compile(r"^([-*+]|\d+[.)])\s")
LIMIT = 600
SKIP = re.compile(r"^((close[sd]?|fix(e[sd])?|resolve[sd]?|follow-up to)\b[^.]*#\d+[^.]*\.?"
                  r"|_requested by\b.*|<!--.*?-->)$", re.I | re.S)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT, encoding="utf-8")


def pull_request(number):
    """Return the pull request from GitHub, or None when it cannot be read."""
    try:
        data = subprocess.run(["gh", "api", f"repos/{REPOSITORY}/pulls/{number}"], cwd=ROOT,
                              capture_output=True, encoding="utf-8", check=True).stdout
        return json.loads(data)
    except (OSError, subprocess.CalledProcessError, ValueError):
        return None


def summary(body):
    """Return the Changelog-en line or the first prose paragraph of a PR description."""
    body = (body or "").replace("\r\n", "\n")
    explicit = re.search(r"^Changelog-en:[ \t]*(.+)$", body, re.M)
    if explicit:
        return explicit.group(1).strip()
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    for paragraph in re.split(r"\n\s*\n", body):
        lines = [line.strip() for line in paragraph.strip().splitlines()
                 if not SKIP.match(line.strip())]
        if lines and lines[0].startswith("#"):
            lines = lines[1:]
        text = " ".join(lines).strip()
        if text and not SKIP.match(text) and not LIST.match(text):
            return shorten(text)
    return ""


def shorten(text):
    """Keep whole sentences up to LIMIT characters."""
    if len(text) <= LIMIT:
        return text
    cut = max(text.rfind(". ", 0, LIMIT), text.rfind("; ", 0, LIMIT))
    return text[:cut + 1] if cut > 0 else text[:LIMIT].rstrip() + "…"


def pull_request_entry(number, fallback_title):
    data = pull_request(number) or {}
    title = (data.get("title") or fallback_title or f"Pull request #{number}").strip()
    title = re.sub(rf"\s*\(#{number}\)$", "", title)
    url = data.get("html_url") or f"https://github.com/{REPOSITORY}/pull/{number}"
    text = summary(data.get("body"))
    return [f"- **{title}** ([#{number}]({url}))" + (f": {text}" if text else "")]


def entry(commit):
    message = git("show", "-s", "--format=%B", commit)
    subject, _, rest = message.partition("\n")
    merged = MERGE.match(subject) or SQUASH.search(subject.strip())
    if merged:
        merge = MERGE.match(subject)
        if merge:
            fallback = merge.group(2) or (rest.strip().splitlines() or [""])[0]
        else:
            fallback = SQUASH.sub("", subject).strip()
        return pull_request_entry(int(merged.group(1)), fallback)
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
    # Only the first-parent history: a merged pull request is one entry, not one per branch commit.
    options = ["-1"] if latest_only else ["--reverse", "--first-parent"]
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
