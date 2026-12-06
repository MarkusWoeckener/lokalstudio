"""Select the nightly build from published releases and the checked-out Git history."""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from changelog import changelog

BERLIN = ZoneInfo("Europe/Berlin")


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf-8").strip()


def plan(releases, head, now):
    """Return the tag and changelog range to build, or None when no build is due.

    GitHub may start the scheduled run hours late, so the start time is not checked.
    At most one nightly is published per Berlin calendar date.
    """
    nightlies = [r for r in releases if r["tag_name"].startswith("nightly-")
                 and not r["draft"] and r["published_at"]]
    previous = max(nightlies, key=lambda r: (r["published_at"], r["id"]), default=None)
    if previous:
        published = datetime.fromisoformat(previous["published_at"]).astimezone(BERLIN)
        last = git("rev-parse", "--verify", f'refs/tags/{previous["tag_name"]}^{{commit}}')
        if published.date() >= now.date() or last == head:
            return None
        if subprocess.run(["git", "merge-base", "--is-ancestor", last, head]).returncode == 0:
            return f"nightly-{now.date()}", f"{last}..{head}"
    return f"nightly-{now.date()}", head


if __name__ == "__main__":
    releases = [r for page in json.load(sys.stdin) for r in page]
    head = os.environ["GITHUB_SHA"]
    selection = plan(releases, head, datetime.now(BERLIN))
    if selection:
        tag, changes = selection
        (Path(os.environ["RUNNER_TEMP"]) / "CHANGELOG.md").write_text(
            changelog(changes, tag), encoding="utf-8")
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            print(f"tag={tag}", file=output)
        print(f"Building {tag} from {head}.")
    else:
        print("No nightly build is due.")
