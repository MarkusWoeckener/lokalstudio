"""Check when the nightly workflow publishes a new prerelease."""
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

from nightly import BERLIN, plan


def git(cwd, *args):
    return subprocess.check_output(["git", *args], cwd=cwd, encoding="utf-8").strip()


class NightlyPlanTest(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = self.directory.name
        git(root, "init", "-q")
        for name in ("first", "second"):
            git(root, "-c", "user.name=t", "-c", "user.email=t@example.com",
                "commit", "-q", "--allow-empty", "-m", name)
        self.last = git(root, "rev-parse", "HEAD~1")
        self.head = git(root, "rev-parse", "HEAD")
        git(root, "tag", "nightly-2026-12-04", self.last)
        previous = os.getcwd()
        os.chdir(root)
        self.addCleanup(os.chdir, previous)
        self.addCleanup(self.directory.cleanup)
        self.releases = [{"id": 1, "tag_name": "nightly-2026-12-04", "draft": False,
                          "published_at": "2026-12-04T03:20:52Z"}]

    def at(self, text):
        return datetime.fromisoformat(text).astimezone(BERLIN)

    def test_late_scheduled_run_still_builds_changed_main(self):
        # GitHub started the 03:17 schedule at 11:53 Berlin time on 2026-12-05.
        self.assertEqual(plan(self.releases, self.head, self.at("2026-12-05T10:53:15+00:00")),
                         ("nightly-2026-12-05", f"{self.last}..{self.head}"))

    def test_unchanged_main_is_skipped(self):
        self.assertIsNone(plan(self.releases, self.last, self.at("2026-12-05T02:17:00+00:00")))

    def test_only_one_nightly_per_berlin_date(self):
        self.assertIsNone(plan(self.releases, self.head, self.at("2026-12-04T20:00:00+00:00")))


if __name__ == "__main__":
    unittest.main()
