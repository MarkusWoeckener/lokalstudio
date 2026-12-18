# Runtime requirements and downloads

- **Core tools.** Use Python 3.11 or later with Pillow for the command line and image comparison. Add NumPy and SciPy for photo alignment and film checks. The pystoi wheel for the STOI speech intelligibility test is included with its licence.
- **Blender.** The example scene was tested with Blender 5.3. Put Blender on PATH or set `LOKALSTUDIO_BLENDER` to its executable. [Blender downloads](https://www.blender.org/download/) Blender uses every available processor thread. Set `LOKALSTUDIO_THREADS` to a smaller number to keep the machine responsive or to run several jobs side by side.
- **Film editing.** Provide FFmpeg with PNG, H.264 and AAC support on PATH or set `LOKALSTUDIO_FFMPEG`. [FFmpeg downloads](https://ffmpeg.org/download.html)
- **Web.** The viewer includes three.js and its required modules. Image export needs Node.js, Playwright Core and Chromium. Set `STUDIO_PLAYWRIGHT` and `STUDIO_CHROMIUM` to use your own installations. [Running the web viewer](web-extensions.md)
- **Game engines.** Depending on the task, the optional workflows use Godot, Unity with Windows Build Support, or Unreal with Movie Render Queue. Check the platform and licence for the editor you use. [Engine comparison](game-engines.md) · [Godot](web-3d.md)
- **Image critique.** The optional AI reviewer downloads its Windows runtime and model weights during setup. Set `LOKALSTUDIO_VISION` to choose their storage location. [Setup instructions](look-and-lens.md)
