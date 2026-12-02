# Install Lokalstudio on Windows

[Deutsch](INSTALLATION.md)

Download `Lokalstudio-Windows.zip` from [Releases](https://github.com/MarkusWoeckener/lokalstudio/releases) and choose **Extract All**. Allow about 1.4 GB for the extracted files and the installed copy, in addition to the ZIP. Start in the extracted folder containing `installieren.py` and `dateien.json`.

## Install with an agent

Open that folder as your agent’s workspace. The agent needs access to local files and a terminal. Paste the [English installation prompt](INSTALL-PROMPT.txt) into the chat. It checks Python and Pillow, installs the skill, and tests image comparison. With Blender installed it also renders the example arch and reports the path to the PNG.

## Install from PowerShell

1. Run `py -3.11 --version`. The installer requires Python 3.11 or newer. If you have a newer version, substitute its invocation throughout, for example `py -3.12`. If Python is missing, install it for your user account with the Windows launcher. [Python for Windows](https://www.python.org/downloads/windows/)
2. Run `py -3.11 installieren.py`. The installer checks the skill files against the SHA-256 manifest and prints the installed skill folder. The default is `%USERPROFILE%\.agents\skills\lokalstudio`. For a different agent or a private copy, specify the complete destination, for example `py -3.11 installieren.py --ziel ".\work\lokalstudio"`.
3. Run `py -3.11 -c "from PIL import Image"`. Success produces no output. If Pillow is missing, run `py -3.11 -m pip install Pillow`. If using a virtual environment, use its `python.exe` for both installation and subsequent commands.
4. Change to the skill folder printed in step 2. Run `py -3.11 scripts/studio.py --help`. Look for the commands `example`, `render` and `compare`. To use an agent, open **your project folder** and ask it to use Lokalstudio. If it loads instructions by path, give it the installed `SKILL.md`.
5. With Blender installed, follow [Render your first image](USER-GUIDE.md) to create a scene and a PNG.

## Existing installation

Running the installer again verifies the existing package files. If a file is missing or has changed, it reports the first affected file and stops before copying. To change versions, move the existing skill folder to a backup location outside the agent’s skills directory, then run the installer again. Use the backup to compare or recover local edits.

## Programs for specific tasks

- **Models and rendered images.** Install Blender. The main CLI checks the search path and standard Windows installation folders. For a custom installation, set `$env:LOKALSTUDIO_BLENDER` in the current PowerShell session to the full path of your `blender.exe`. [Blender downloads](https://www.blender.org/download/)
- **Editing and sound.** Use FFmpeg with H.264 and AAC support. Put `ffmpeg.exe` on the search path or set `LOKALSTUDIO_FFMPEG` to the executable. [FFmpeg downloads](https://ffmpeg.org/download.html)
- **Photo alignment, measurement and film analysis.** The relevant tools also need NumPy and SciPy. Install them with `py -3.11 -m pip install numpy scipy`.
- **Web, game engines and specialist tools.** Check the relevant guide for bundled libraries, programs and machine-specific paths. [Runtime requirements (German)](lokalstudio/references/laufzeiten.md)

Copying and verifying the skill works offline. Missing programs and Python packages require a download or installation files transferred in advance.
