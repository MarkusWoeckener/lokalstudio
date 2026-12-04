"""Regression checks for project selection and ambiguous blind-review verdicts."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from abnahme import packets
from project_copy import prepare


class ProjectGuidesTest(unittest.TestCase):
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
