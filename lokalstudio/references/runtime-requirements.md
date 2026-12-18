# Runtime requirements and downloads

- **Core tools.** Use Python 3.11 or later with Pillow for the command line and image comparison. Add NumPy and SciPy for photo alignment and film checks. The pystoi wheel for the STOI speech intelligibility test is included with its licence.
- **Blender.** The example scene was tested with Blender 5.3. The tools find it on PATH and in the standard folders under [operating systems](#operating-systems). Set `LOKALSTUDIO_BLENDER` to select another executable. [Blender downloads](https://www.blender.org/download/) Blender uses every available processor thread. Set `LOKALSTUDIO_THREADS` to a smaller number to keep the machine responsive or to run several jobs side by side. A graphics card is optional. See [graphics card or processor](film-production.md#graphics-card-or-processor).
- **Photo series.** Optional: RealityScan on Windows, or COLMAP with OpenMVS. The tool uses an installed copy and never downloads one. For portable copies, set `LOKALSTUDIO_REALITYSCAN`, `LOKALSTUDIO_COLMAP` or `LOKALSTUDIO_OPENMVS`. [Supported software](photo-series.md#supported-software)
- **Film editing.** Provide FFmpeg with PNG, H.264 and AAC support on PATH or set `LOKALSTUDIO_FFMPEG`. [FFmpeg downloads](https://ffmpeg.org/download.html)
- **Web.** The viewer includes three.js and its required modules. Image export needs Node.js, Playwright Core and Chromium. Set `STUDIO_PLAYWRIGHT` and `STUDIO_CHROMIUM` to use your own installations. [Running the web viewer](web-extensions.md)
- **Game engines.** Depending on the task, the optional workflows use Godot, Unity with Windows Build Support, or Unreal with Movie Render Queue. Check the platform and licence for the editor you use. [Engine comparison](game-engines.md) · [Godot](web-3d.md)
- **Image critique.** The optional AI reviewer runs on Windows x64 and downloads its runtime and model weights during setup. Set `LOKALSTUDIO_VISION` to choose their storage location. [Setup instructions](look-and-lens.md)

## Operating systems

Modeling, materials, Blender rendering, film editing, image comparison and web export run on Windows, macOS and Linux.

| System | Standard Blender folders |
| --- | --- |
| Windows | `%ProgramFiles%\Blender Foundation\Blender *` |
| macOS | `Blender*.app` in `/Applications` and `~/Applications` |
| Linux | `blender*` folders in `/opt`, your home folder, `~/Applications`, `~/.local/opt` and `/usr/local`, then the system package, Snap and Flatpak |

On Linux, prefer the archive from blender.org. Snap and Flatpak versions can be blocked from reading project folders.

These workflows run only on Windows:

- **Unreal renders, gameplay routes and the Unreal collision check.** They start the editor on a private Windows desktop.
- **The Unity and Unreal cutscene.** Its Unity player is a Windows build.
- **The bundled AI image reviewer.** `vision-setup` installs a Windows x64 runtime. Review by your own agent and measured image comparisons work on every system.
