import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class InstallerTest(unittest.TestCase):
    def test_first_install_repeat_and_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            repository = Path(__file__).resolve().parents[1]
            installer = root / "install.py"
            for name in (installer.name, "installieren.py"):
                shutil.copyfile(repository / name, root / name)
            source = root / "lokalstudio" / "SKILL.md"
            source.parent.mkdir()
            source.write_bytes(b"example")
            (root / "dateien.json").write_text(json.dumps({
                source.name: hashlib.sha256(source.read_bytes()).hexdigest()
            }))
            target = root / "installed skill"
            command = [sys.executable, str(installer), "--target", str(target)]
            first = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn("Installed and verified", first.stdout)
            second = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn("already installed", second.stdout)
            legacy = [sys.executable, str(root / "installieren.py"), "--ziel", str(target)]
            third = subprocess.run(legacy, capture_output=True, text=True, check=True)
            self.assertIn("already installed", third.stdout)
            local_file = target / source.name
            local_file.write_bytes(b"local changes")
            conflict = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(conflict.returncode, 0)
            self.assertIn(str(local_file), conflict.stderr)
            self.assertIn("INSTALL.md", conflict.stderr)
            self.assertEqual(local_file.read_bytes(), b"local changes")
