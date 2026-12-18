"""Share the processor between Blender processes."""
import os
from pathlib import Path
import sys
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


if __name__ == "__main__":
    unittest.main()
