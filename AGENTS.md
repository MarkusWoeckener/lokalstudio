# Agent instructions

These rules apply to every AI agent that works in this repository (Codex, Claude and others).

## Pull request descriptions feed the release notes

Each nightly release lists every merged pull request as one entry: its title, a link and the
first paragraph of its description (see `tools/changelog.py`). Write that paragraph for the
people who read the release notes:

- Start the description with the summary paragraph. "Closes #N" lines, attribution lines and
  HTML comments may come before it; they are skipped. Headings and lists are not used as the
  summary, so do not open with them.
- Write one to three short English sentences that say what was added, changed or fixed, from the
  user's point of view: the new command or option, the visible effect, or the bug that no longer
  happens. Leave out test details, measurements and implementation notes; they belong in later
  paragraphs.
- Keep it under about 600 characters. Longer text is cut at a sentence boundary.
- If the first paragraph cannot serve as the summary, add a line `Changelog-en: <summary>`
  anywhere in the description. That line is used instead.
- Use a short pull request title that names the change, because it is the entry's heading.

Commits pushed directly to `main` without a pull request should end with a
`Changelog-en: <summary>` trailer. Without one, the release notes only list the changed files.

Example:

```
Closes #85.

Adds a railing generator that builds a straight railing from project dimensions. Length and post
spacing stay editable in the saved Blender file.

Tested in Blender 5.3 ...
```

## Test only what the change affects

Run the tests that cover the files you changed, and nothing else. Do not run the whole suite, the
Windows ZIP acceptance run or Blender tests for code you did not touch, and do not repeat a run
that already passed when no file changed since. Documentation-only changes need only
`tests/test_project_guides.py`.
