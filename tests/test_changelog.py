"""Check that release notes summarize each merged pull request once."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import changelog


class SummaryTest(unittest.TestCase):
    def test_first_prose_paragraph(self):
        body = ("<!-- attribution -->\n_Requested by **Markus** · [thread](x)_\n\n"
                "Closes #12.\n\n## What changed\n\nAdds a railing generator.\nLength stays editable.\n\n"
                "Tested in Blender.")
        self.assertEqual(changelog.summary(body),
                         "Adds a railing generator. Length stays editable.")

    def test_closing_line_inside_paragraph_is_dropped(self):
        self.assertEqual(changelog.summary("Closes #88.\nFixes the late nightly."),
                         "Fixes the late nightly.")

    def test_explicit_line_wins(self):
        body = "Long technical paragraph.\n\nChangelog-en: Nightlies now build after late runs."
        self.assertEqual(changelog.summary(body), "Nightlies now build after late runs.")

    def test_lists_are_skipped_and_long_text_is_shortened(self):
        sentence = "This sentence is exactly long enough to matter here. "
        text = changelog.summary("- item one\n- item two\n\n" + sentence * 20)
        self.assertLessEqual(len(text), changelog.LIMIT)
        self.assertTrue(text.endswith("here."))

    def test_empty_body(self):
        self.assertEqual(changelog.summary(None), "")


class ChangelogTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.commit("a.txt", "Start")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.commit("b.txt", "Direct change\n\nChangelog-en: Added a direct note.")
        self.git("checkout", "-q", "-b", "feature")
        self.commit("c.txt", "Branch work one")
        self.commit("d.txt", "Branch work two")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "feature", "-m",
                 "Merge pull request #7 from owner/feature\n\nAdd the feature")
        self.commit("e.txt", "Squashed change (#8)")
        self.git("checkout", "-q", "-b", "older")
        self.commit("f.txt", "Older branch work")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "older", "-m", "Merge pull request #9: Older style")

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
            cwd=self.root, encoding="utf-8")

    def commit(self, name, message):
        (self.root / name).write_text(name, encoding="utf-8")
        self.git("add", name)
        self.git("commit", "-q", "-m", message)

    def notes(self, pulls):
        with mock.patch.object(changelog, "ROOT", self.root), \
                mock.patch.object(changelog, "REPOSITORY", "owner/repo"), \
                mock.patch.object(changelog, "pull_request", side_effect=pulls.get):
            return changelog.changelog(f"{self.base}..HEAD", "nightly-test")

    def test_one_entry_per_pull_request(self):
        notes = self.notes({7: {"title": "Add the feature", "body": "Closes #1.\n\nAdds a feature.",
                                "html_url": "https://github.com/owner/repo/pull/7"}})
        entries = [line for line in notes.splitlines() if line.startswith("- ")]
        self.assertTrue(entries[0].startswith("- Added a direct note. ("))
        self.assertEqual(entries[1], "- **Add the feature** "
                         "([#7](https://github.com/owner/repo/pull/7)): Adds a feature.")
        self.assertEqual(entries[2], "- **Squashed change** ([#8](https://github.com/owner/repo/pull/8))")
        self.assertEqual(entries[3], "- **Older style** ([#9](https://github.com/owner/repo/pull/9))")
        self.assertEqual(len(entries), 4)
        self.assertNotIn("Branch work", notes)
        self.assertNotIn("c.txt", notes)
        self.assertNotIn("f.txt", notes)

    def test_without_github_uses_merge_title(self):
        notes = self.notes({})
        self.assertIn("- **Add the feature** ([#7](https://github.com/owner/repo/pull/7))", notes)


if __name__ == "__main__":
    unittest.main()
