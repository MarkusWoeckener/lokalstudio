"""Find Blender and share the processor between its processes."""
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lokalstudio" / "scripts"))
import blender_launch


class ThreadsTest(unittest.TestCase):
    def count(self, workers=1, limit=None, available=12):
        env = {} if limit is None else {"LOKALSTUDIO_THREADS": limit}
        with mock.patch.dict(os.environ, env), \
             mock.patch.object(os, "sched_getaffinity", lambda _: set(range(available)), create=True):
            if limit is None:
                os.environ.pop("LOKALSTUDIO_THREADS", None)
            return blender_launch.threads(workers)

    def test_one_job_uses_every_available_thread(self):
        self.assertEqual(self.count(), 12)

    def test_parallel_workers_share_the_threads(self):
        self.assertEqual(self.count(workers=3), 4)
        self.assertEqual(self.count(workers=50), 1)

    def test_limit_only_lowers_the_count(self):
        self.assertEqual(self.count(limit="6"), 6)
        self.assertEqual(self.count(workers=2, limit="6"), 3)
        self.assertEqual(self.count(limit="64"), 12)

    def test_invalid_limit_is_reported(self):
        for value in ("0", "-2", "many"):
            with self.assertRaisesRegex(ValueError, "LOKALSTUDIO_THREADS"):
                self.count(limit=value)


class LocationsTest(unittest.TestCase):
    def found(self, system, files, environment=None):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            for name in files:
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                (root / name).touch()
            environment = {key: str(root / value) for key, value in (environment or {}).items()}
            paths = blender_launch.standard_locations(system, root / "home", environment, root)
            return [path.relative_to(root).as_posix() for path in paths]

    def test_windows_prefers_the_newest_version(self):
        files = [f"Programs/Blender Foundation/Blender {v}/blender.exe" for v in ("4.5", "10.0", "5.3")]
        self.assertEqual(self.found("win32", files, {"ProgramFiles": "Programs"}), [files[1], files[2], files[0]])
        self.assertEqual(self.found("win32", files), [])

    def test_macos_applications(self):
        files = ["Applications/Blender.app/Contents/MacOS/Blender",
                 "home/Applications/Blender 4.5.app/Contents/MacOS/Blender"]
        self.assertEqual(self.found("darwin", files), files)

    def test_linux_archives_before_snap_and_flatpak(self):
        files = ["opt/blender-5.3.0-linux-x64/blender", "opt/blender-4.5.3-linux-x64/blender",
                 "home/blender-5.2.0-linux-x64/blender", "snap/bin/blender",
                 "var/lib/flatpak/exports/bin/org.blender.Blender"]
        self.assertEqual(self.found("linux", files), files)

    def test_environment_variable_takes_precedence(self):
        with TemporaryDirectory() as folder:
            chosen, standard = Path(folder) / "chosen-blender", Path(folder) / "blender"
            chosen.touch()
            standard.touch()
            with mock.patch.object(blender_launch, "standard_locations", return_value=[standard]), \
                 mock.patch.object(blender_launch.shutil, "which", return_value=None):
                with mock.patch.dict(os.environ, LOKALSTUDIO_BLENDER=str(chosen)):
                    self.assertEqual(blender_launch.blender(), str(chosen.resolve()))
                with mock.patch.dict(os.environ):
                    os.environ.pop("LOKALSTUDIO_BLENDER", None)
                    self.assertEqual(blender_launch.blender(), str(standard.resolve()))

    def test_archive_wins_over_snap_on_path(self):
        with TemporaryDirectory() as folder:
            snap, archive, other = (Path(folder) / name / "blender" for name in ("snap/bin", "opt", "bin"))
            for path in (snap, archive, other):
                path.parent.mkdir(parents=True)
                path.touch()
            with mock.patch.object(blender_launch, "standard_locations", side_effect=lambda *_: [archive, snap]), \
                 mock.patch.dict(os.environ):
                os.environ.pop("LOKALSTUDIO_BLENDER", None)
                for found, expected in ((snap, archive), (other, other), (None, archive)):
                    with mock.patch.object(blender_launch.shutil, "which", return_value=found and str(found)):
                        self.assertEqual(blender_launch.blender(), str(expected.resolve()))

    @unittest.skipIf(sys.platform == "win32", "Creating links needs extra rights on Windows.")
    def test_snap_launcher_keeps_its_command_name(self):
        with TemporaryDirectory() as folder:
            launcher, command = Path(folder) / "snap", Path(folder) / "blender"
            launcher.touch()
            command.symlink_to(launcher)
            with mock.patch.dict(os.environ, LOKALSTUDIO_BLENDER=str(command)):
                self.assertEqual(blender_launch.blender(), str(command))


if __name__ == "__main__":
    unittest.main()
