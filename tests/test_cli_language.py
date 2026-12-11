"""English and compatibility commands must exercise the same production handlers."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"


class CommandLanguageTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run([sys.executable, "-B", *args], capture_output=True, text=True,
                              encoding="utf8", env={**os.environ, "PYTHONUTF8": "1"})

    def test_legacy_script_names_run_the_english_scripts(self):
        legacy = [p for p in SCRIPTS.glob("*.py") if "Legacy German name of" in p.read_text("utf8")]
        self.assertGreaterEqual(len(legacy), 40)
        for path in legacy:
            target = path.read_text("utf8").split("Legacy German name of ", 1)[1].split(",", 1)[0]
            self.assertTrue((SCRIPTS / target).is_file(), path.name)
        result = self.run_cli(SCRIPTS / "modellbau.py", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("usage: model_builder.py"), result.stdout)

    def test_english_and_legacy_silhouette_commands(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            commands = ((SCRIPTS / "run_tool.py", "shape-study", "templates", "--output"),
                        (SCRIPTS / "formstudie.py", "vorlagen", "--ausgabe"))
            images = []
            for index, command in enumerate(commands):
                output = root / str(index)
                completed = self.run_cli(*command, output)
                self.assertEqual(completed.returncode, 0, completed.stderr)
                images.append({p.name:p.read_bytes() for p in output.glob("*.png")})
                repeated = self.run_cli(*command, output)
                self.assertEqual(repeated.returncode, 1)
                self.assertIn("already exists", repeated.stderr)
            self.assertEqual(len(images[0]), 2)
            self.assertEqual(images[0], images[1])

    def test_english_help_preserves_legacy_spellings(self):
        result = self.run_cli(SCRIPTS / "run_tool.py", "production", "variants", "--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--frame FRAME, --bild FRAME", result.stdout)
        self.assertIn("legacy aliases", result.stdout)
