"""Build and render a new one-second Unreal project without showing a window."""
import argparse
import json
from pathlib import Path
import subprocess

from unreal_render import private_run, render


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True, help="Neuer Projektordner")
    parser.add_argument("--ffmpeg", type=Path, help="Optional zusätzlich eine MP4 kodieren")
    args = parser.parse_args()
    editor = args.editor.resolve(strict=True)
    ffmpeg = args.ffmpeg.resolve(strict=True) if args.ffmpeg else None
    target = args.directory.resolve()
    target.mkdir(parents=True, exist_ok=False)
    (target / ".lokalstudio-new-example").touch()
    project = target / "LokalstudioFilm.uproject"
    project.write_text(json.dumps({
        "FileVersion": 3, "EngineAssociation": "5.8",
        "Plugins": [{"Name": name, "Enabled": True} for name in
                    ["MovieRenderPipeline", "PythonScriptPlugin", "SequencerScripting", "EditorScriptingUtilities"]],
    }, indent=2), encoding="utf-8")
    config = target / "Config"
    config.mkdir()
    (config / "DefaultEngine.ini").write_text(
        "[/Script/EngineSettings.GameMapsSettings]\nGameDefaultMap=/Engine/Maps/Entry\n"
        "EditorStartupMap=/Engine/Maps/Entry\n\n[/Script/Engine.RendererSettings]\n"
        "r.AllowStaticLighting=False\nr.DynamicGlobalIlluminationMethod=0\n"
        "r.ReflectionMethod=0\nr.RayTracing=False\nr.Shadow.Virtual.Enable=0\n"
        "r.Nanite.ProjectEnabled=False\nr.DefaultFeature.AutoExposure=False\n", encoding="utf-8")
    script = Path(__file__).with_name("unreal_example_assets.py").resolve()
    status = private_run(editor, ["-run=pythonscript", "-script=" + str(script), "-nullrhi"],
                         project, target / "build.log")
    if status or not (target / "Content/Film/PNG.uasset").is_file():
        raise RuntimeError(f"Asset-Aufbau fehlgeschlagen. Siehe {target / 'build.log'}")
    status = render(editor, project, "/Game/Film/Set", "/Game/Film/Clip.Clip",
                    "/Game/Film/PNG.PNG", target / "render.log")
    frames = target / "frames"
    if status or any(not (frames / f"clip_{i:04}.png").is_file() for i in range(24)):
        raise RuntimeError(f"Die erwarteten 24 Bilder fehlen. Siehe {target / 'render.log'}")
    print(frames)
    if ffmpeg:
        movie = target / "clip.mp4"
        subprocess.run([str(ffmpeg), "-hide_banner", "-loglevel", "error", "-n",
                        "-framerate", "24", "-i", str(frames / "clip_%04d.png"),
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(movie)], check=True)
        print(movie)


if __name__ == "__main__":
    main()
