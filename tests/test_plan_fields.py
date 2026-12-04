"""Exercise English and legacy plan inputs at their actual file boundaries."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from modellplan import prepare
from plan_fields import plan_fields


class PlanFieldsTest(unittest.TestCase):
    def test_named_sources_and_nested_conflicts(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "drawing.txt").write_text("target 42 cm")
            plan = {"goal": "Chair", "sources": {"file": {"file": "drawing.txt"}},
                    "steps": [{"name": "Fit", "work": "Check height", "sources": ["file"],
                               "findings": {"steps": {"observations": {"file": "42 cm"},
                                                      "source_priority": ["file"]}}}]}
            path = root / "plan.json"
            path.write_text(json.dumps(plan))
            result = prepare(path)
            self.assertEqual(result["schritte"][0]["befunde"]["steps"]["aussagen"], {"file": "42 cm"})
            plan["quellen"] = {"file": {"datei": "drawing.txt"}}
            self.assertEqual(plan_fields(plan, "model_plan")["quellen"],
                             {"file": {"datei": "drawing.txt"}})
            plan["sources"]["file"]["datei"] = "other.txt"
            path.write_text(json.dumps(plan))
            with self.assertRaisesRegex(ValueError, "Conflicting values"):
                prepare(path)

    def test_film_brief_generates_an_english_plan_usable_for_editing(self):
        brief = {"title": "Stone", "design": {"goal": "Show the rim"}, "fps": 24,
                 "shots": [{"id": "rim", "camera": "Camera", "subject": "Rim",
                            "focal_length_mm": 40, "duration_s": 0.5}]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cmd = [sys.executable, str(SCRIPTS / "produktion.py")]
            for index, source in enumerate((brief, plan_fields(brief, "film"))):
                with self.subTest(index=index):
                    project = root / str(index)
                    project.mkdir()
                    (project / "brief.json").write_text(json.dumps(source))
                    subprocess.run([*cmd, "plan", "--briefing", "brief.json", "--ausgabe", "plan"],
                                   cwd=project, check=True, capture_output=True)
                    film = json.loads((project / "plan/filmplan.json").read_text("utf8"))
                    self.assertEqual(film["shots"][0]["focal_length_mm"], 40)
                    self.assertEqual(film["shots"][0]["end"], 12)
                    subprocess.run([*cmd, "schnittplan", "plan/filmplan.json", "--ausgabe", "edit"],
                                   cwd=project, check=True, capture_output=True)
                    self.assertEqual(json.loads((project / "edit/schnitt.json").read_text("utf8"))["shots"][0]["end"], 12)
