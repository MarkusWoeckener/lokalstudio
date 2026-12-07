"""Check that a late scheduled run still selects the day's nightly build."""
from datetime import datetime
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import nightly

BERLIN = nightly.BERLIN
LAST = "a" * 40
HEAD = "b" * 40


def release(published_at):
    return {"tag_name": "nightly-2026-12-04", "draft": False,
            "published_at": published_at, "id": 1}


class NightlyPlanTest(unittest.TestCase):
    def plan(self, releases, now, ancestor=True):
        with mock.patch.object(nightly, "git", return_value=LAST), \
                mock.patch.object(nightly.subprocess, "run",
                                  return_value=subprocess.CompletedProcess([], 0 if ancestor else 1)):
            return nightly.plan(releases, HEAD, now)

    def test_late_run_still_builds(self):
        now = datetime(2026, 12, 6, 11, 32, tzinfo=BERLIN)
        self.assertEqual(self.plan([release("2026-12-04T02:30:00Z")], now),
                         ("nightly-2026-12-06", f"{LAST}..{HEAD}"))

    def test_one_nightly_per_day(self):
        now = datetime(2026, 12, 6, 23, 0, tzinfo=BERLIN)
        self.assertIsNone(self.plan([release("2026-12-06T10:40:00Z")], now))

    def test_no_changes_no_build(self):
        now = datetime(2026, 12, 6, 11, 32, tzinfo=BERLIN)
        with mock.patch.object(nightly, "git", return_value=HEAD):
            self.assertIsNone(nightly.plan([release("2026-12-04T02:30:00Z")], HEAD, now))

    def test_first_nightly(self):
        now = datetime(2026, 12, 6, 15, 0, tzinfo=BERLIN)
        self.assertEqual(self.plan([], now), ("nightly-2026-12-06", HEAD))


if __name__ == "__main__":
    unittest.main()
