"""Regression checks for guide links, project selection and ambiguous blind-review verdicts."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(ROOT / "tools"))

from abnahme import packets
from project_copy import prepare
from paket import GUIDES

LINK = re.compile(r"\]\(<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\)|(?:href|src)=\"([^\"]+)\"")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.M | re.S)


def anchors(path, cache={}):
    """Return the fragment ids GitHub generates for a Markdown file, or the ids of an HTML page."""
    if path not in cache:
        text = path.read_text(encoding="utf-8")
        ids = set(re.findall(r"\b(?:id|name)=\"([^\"]+)\"", text))
        if path.suffix == ".md":
            seen = {}
            for heading in re.findall(r"^#{1,6}[ \t]+(.+?)[ \t#]*$", FENCE.sub("", text), re.M):
                heading = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
                slug = re.sub(r"[^\w\- ]", "", heading.lower().replace("`", "")).replace(" ", "-")
                count = seen.get(slug, 0)
                seen[slug] = count + 1
                ids.add(slug if count == 0 else f"{slug}-{count}")
        cache[path] = ids
    return cache[path]


def broken_links(files, available):
    """List relative links in files whose target is not in available or whose anchor is missing."""
    broken = []
    for name in files:
        source = ROOT / name
        text = FENCE.sub("", source.read_text(encoding="utf-8")) if source.suffix == ".md" else source.read_text(encoding="utf-8")
        for markdown, html in LINK.findall(text):
            link = markdown or html
            if re.match(r"[a-z][a-z0-9+.-]*:|//", link, re.I):
                continue
            path, _, fragment = link.partition("#")
            path = path.partition("?")[0]
            target = (source.parent / path).resolve() if path else source
            try:
                relative = target.relative_to(ROOT).as_posix()
            except ValueError:
                broken.append(f"{name}: {link} leaves the repository")
                continue
            if not any(relative == entry or entry.startswith(relative + "/") for entry in available):
                broken.append(f"{name}: {link}")
            elif fragment and target.suffix in (".md", ".html") and fragment not in anchors(target):
                broken.append(f"{name}: {link} (missing anchor)")
    return broken


class ProjectGuidesTest(unittest.TestCase):
    def test_guide_links_resolve_in_the_repository_and_the_release_zip(self):
        tracked = [name for name in subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
                   if name and (ROOT / name).is_file()]
        documents = [name for name in tracked if name.endswith((".md", ".html")) and "/vendor/" not in name]
        self.assertEqual(broken_links(documents, tracked), [])
        packaged = [name for name in tracked if name in GUIDES or name.startswith("lokalstudio/")]
        self.assertEqual(broken_links([name for name in documents if name in packaged], packaged), [])

    def test_unmarked_folders_are_never_adopted(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            with patch.object(Path, "cwd", return_value=root):
                for kind, entry in (("web", "index.html"), ("game", "project.godot")):
                    folder = root / kind
                    folder.mkdir()
                    (folder / entry).write_text("existing project")
                    with self.assertRaisesRegex(ValueError, "Unrecognized"):
                        prepare(kind, kind)
                    self.assertEqual(list(folder.iterdir()), [folder / entry])
                    self.assertEqual((folder / entry).read_text(), "existing project")

    def test_special_verdicts_cannot_be_candidate_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            for name in ("equivalent", "undecidable"):
                manifest.write_text(json.dumps({
                    "candidates": {name: "a.png", "revision": "b.png"},
                    "reviewers": ["A", "B"], "criteria": ["edge"],
                }))
                with self.assertRaisesRegex(ValueError, "reserved"):
                    packets(manifest, root / "round", english=True)
                self.assertFalse((root / "round").exists())
