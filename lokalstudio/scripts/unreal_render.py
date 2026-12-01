"""Render an existing Unreal MRQ preset and Level Sequence on an invisible Windows desktop."""
import argparse
from pathlib import Path
from private_desktop import run


def private_run(editor, arguments, project, log):
    if not editor.is_file() or editor.name.lower() != "unrealeditor-cmd.exe":
        raise ValueError("UnrealEditor-Cmd.exe angeben.")
    if not project.is_file() or project.suffix.lower() != ".uproject":
        raise ValueError("Eine vorhandene .uproject-Datei angeben.")
    if log.exists():
        raise FileExistsError(log)
    log.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(project), *arguments, "-unattended", "-nopause",
               "-nosplash", "-nosound", "-NoLoadingScreen", "-NoCrashDialog",
               "-NoLiveCoding", "-NoAnalytics", "-nop4", "-NoHMD",
               "-abslog=" + str(log)]
    return run(editor, cmd, project.parent)


def render(editor, project, map_name, sequence, preset, log):
    flags = [map_name, "-game", "-RenderOffscreen", "-windowed", "-ResX=320", "-ResY=180",
             "-LevelSequence=" + sequence, "-MoviePipelineConfig=" + preset]
    return private_run(editor.resolve(), flags, project.resolve(), log.resolve())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--editor", required=True, type=Path)
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--map", required=True, help="Map-Paket, z. B. /Game/Film/Set")
    parser.add_argument("--sequence", required=True, help="Assetpfad inkl. Objektname")
    parser.add_argument("--preset", required=True, help="MRQ Primary Config inkl. Objektname")
    parser.add_argument("--log", required=True, type=Path, help="Neue Protokolldatei")
    args = parser.parse_args()
    return render(args.editor, args.project, args.map, args.sequence, args.preset, args.log)


if __name__ == "__main__":
    raise SystemExit(main())
