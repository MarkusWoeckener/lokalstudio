# Install Lokalstudio

Download `Lokalstudio-Windows.zip` from [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases) and extract it. The same ZIP works on Windows, macOS and Linux. Allow about 1.4 GB for the extracted files and the installed copy, in addition to the ZIP. Start in the extracted folder containing `install.py` and `dateien.json`.

## Install with an agent

Open that folder as your agent’s workspace. The agent needs access to local files and a terminal. Paste the [English installation prompt](INSTALL-PROMPT.txt) into the chat. It checks Python and Pillow, installs the skill, and tests image comparison. With Blender installed it also renders the example arch and reports the path to the PNG.

## Install from PowerShell on Windows

1. Run `py -3.11 --version`. The installer requires Python 3.11 or newer. If you have a newer version, substitute its invocation throughout, for example `py -3.12`. If Python is missing, install it for your user account with the Windows launcher. [Python for Windows](https://www.python.org/downloads/windows/)
2. Run `py -3.11 install.py`. The installer checks the skill files against the SHA-256 manifest and prints the installed skill folder. The default is `%USERPROFILE%\.agents\skills\lokalstudio`. For a different agent or a private copy, specify the complete destination, for example `py -3.11 install.py --target ".\work\lokalstudio"`.
3. Run `py -3.11 -c "from PIL import Image"`. Success produces no output. If Pillow is missing, run `py -3.11 -m pip install Pillow`. If using a virtual environment, use its `python.exe` for both installation and subsequent commands.
4. Change to the skill folder printed in step 2. Run `py -3.11 scripts/studio.py --help`. Look for the commands `example`, `render` and `compare`. To use an agent, open **your project folder** and ask it to use Lokalstudio. If it loads instructions by path, give it the installed `SKILL.md`.
5. With Blender installed, follow [Render your first image](USER-GUIDE.md) to create a scene and a PNG.

## Install from a terminal on macOS or Linux

1. Run `python3 --version`. The installer requires Python 3.11 or newer. The Python included with macOS is older, so install a current version from [python.org](https://www.python.org/downloads/) or Homebrew. On Linux, use your package manager.
2. Create a virtual environment and install Pillow, NumPy and SciPy. On Debian and Ubuntu this needs the `python3-venv` package.

   ```bash
   python3 -m venv ~/.venvs/lokalstudio
   source ~/.venvs/lokalstudio/bin/activate
   python -m pip install Pillow numpy scipy
   ```

3. In the extracted folder, run `python install.py`. The default destination is `~/.agents/skills/lokalstudio`. For a different agent, add `--target` with the complete destination.
4. Run `python ~/.agents/skills/lokalstudio/scripts/studio.py --help`. Look for the commands `example`, `render` and `compare`. Activate the environment in each new terminal, or tell your agent to use `~/.venvs/lokalstudio/bin/python`.
5. Install Blender. On macOS, drag it to **Applications**. On Linux, unpack the archive from blender.org into `/opt` or your home folder and keep its `blender-…` folder name. Snap and Flatpak versions can be blocked from reading project folders.
6. Create the example scene and render one small image:

   ```bash
   mkdir -p ~/lokalstudio-test && cd ~/lokalstudio-test
   skill="$HOME/.agents/skills/lokalstudio"
   python "$skill/scripts/studio.py" example arch.blend
   python "$skill/scripts/studio.py" render arch.blend frames --start 1 --end 1 --scale 25 --samples 2
   ```

   The result is `frames/frame-000001.png` with 320 × 180 pixels.

The guides show PowerShell commands. The arguments are the same in bash and zsh. Some engine workflows and the bundled image reviewer need Windows. [Operating systems](lokalstudio/references/runtime-requirements.md#operating-systems)

## Existing installation

Running the installer again verifies the existing package files. If a file is missing or has changed, it reports the first affected file and stops before copying. To change versions, move the existing skill folder to a backup location outside the agent’s skills directory, then run the installer again. Use the backup to compare or recover local edits.

## Programs for specific tasks

- **Models and rendered images.** Install Blender. The tools check the search path and the standard installation folders of your system. For a custom installation, set `LOKALSTUDIO_BLENDER` to the full path of the executable: `$env:LOKALSTUDIO_BLENDER = "…"` in PowerShell, `export LOKALSTUDIO_BLENDER="…"` in bash or zsh. [Blender downloads](https://www.blender.org/download/)
- **Editing and sound.** Use FFmpeg with H.264 and AAC support. Put `ffmpeg` on the search path or set `LOKALSTUDIO_FFMPEG` to the executable. [FFmpeg downloads](https://ffmpeg.org/download.html)
- **Photo alignment, measurement and film analysis.** The relevant tools also need NumPy and SciPy. Install them with `py -3.11 -m pip install numpy scipy` on Windows. The macOS and Linux steps above include them.
- **Web, game engines and specialist tools.** Check the relevant guide for bundled libraries, programs and machine-specific paths. [Runtime requirements](lokalstudio/references/runtime-requirements.md)

Copying and verifying the skill works offline. Missing programs and Python packages require a download or installation files transferred in advance.
