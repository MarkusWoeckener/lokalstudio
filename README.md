# Lokalstudio

Lokalstudio is a toolkit for local 3D production. Compare a model with a reference photograph, study a material under two lighting setups, or turn a Blender scene into a film with sound. Use it with any agent that can read local files and run commands, or run it directly with Python.

## Get started

1. Open [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases?q=draft%3Afalse), choose the most recent Nightly and extract `Lokalstudio-Windows.zip`.
2. Open the extracted folder in your agent and paste the [installation prompt](INSTALL-PROMPT.txt), or run `py -3.11 install.py` there in PowerShell, `python3 install.py` on macOS and Linux. The ZIP is the same for all three systems. The installer verifies the files and prints the skill folder. The arch example requires Python 3.11 or newer, Pillow and Blender. [Installation guide](INSTALL.md)
3. Open your project folder in the agent and ask it to create the example arch and render frame 1 in the background. The [first-render guide](USER-GUIDE.md) gives the full agent request, equivalent PowerShell commands and the expected 320 × 180 PNG.

## Choose a workflow

- **Build a Blender asset from a drawing.** Turn a dimensioned reference sheet into a hollow, two-handled clay jar. The worked example includes the sheet, a prompt, a finished render and measurements from the saved mesh. [Storage jar tutorial](lokalstudio/references/storage-jar/tutorial.md)
- **Model and photograph.** Mark corresponding points in both, align the camera, then measure the visible outline in pixels. [Model planning](lokalstudio/references/model-planning.md) · [Photo alignment](lokalstudio/references/film-workshop.md)
- **Material comparison.** Keep the camera and lighting fixed while you vary the surface. [Material studio](lokalstudio/references/material-studio.md)
- **Image sequence and sound.** Set the frame rate, shots and audio tracks in an edit plan, then export an MP4 with FFmpeg. [Film production](lokalstudio/references/film-production.md)
- **Interactive model.** Explore a GLB with the keyboard-accessible camera controls in the included web viewer. [Web 3D](lokalstudio/references/web-3d.md)

For more tasks, examples and optional dependencies, see the [tool guide](TOOLS.md) and [runtime requirements](lokalstudio/references/runtime-requirements.md).

## For AI agents

The entry point is `lokalstudio/SKILL.md`. For automatic discovery, install into your agent’s skill directory using `install.py --target <directory>/lokalstudio`. If your agent loads instructions by path, point it to the installed `SKILL.md`. Run the specialist examples from the user’s project folder with `$skill` pointing to the installation. Use a new project subfolder for results. Verify the requested output, for example by reading the PNG or comparing the measured dimensions with the target. Get the desktop user's consent before opening interactive windows or running input tests. [Skill index and setup](lokalstudio/SKILL.md)

## Development and releases

The installable skill lives in `lokalstudio/`. At 03:17 Europe/Berlin each night, the workflow compares `main` with the last published Nightly. A new commit produces one dated prerelease with a ZIP and changelog. An unchanged commit skips the build. Each build identifies its source commit and includes SHA-256 checksums for the skill files. To build from the repository root, run `python tools/package.py --output dist/Lokalstudio-Windows.zip`. The builder packages Git-tracked files. Extract the ZIP before running its installer.

Write user-facing release notes in English. Add a `Changelog-en: …` trailer to a commit for a descriptive entry. Without one, the builder summarizes added, updated and removed files in English. The release page and ZIP use the same changelog.

Original code and documentation are covered by the [MIT license](lokalstudio/LICENSE.txt). Bundled third-party components retain their own license notices.
