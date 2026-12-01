"""Import and verify a local FBX in a fresh Unity project without a display."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess


def installed_editor():
    override = os.environ.get("LOKALSTUDIO_UNITY")
    if override:
        return Path(override)
    if not os.environ.get("ProgramFiles"):
        return None
    folders = Path(os.environ["ProgramFiles"])
    editors = [p for p in folders.glob("Unity */Editor/Unity.exe") if p.is_file()]
    def version_key(editor):
        return tuple(map(int, re.findall(r"\d+", editor.parents[1].name)))
    return max(editors, key=version_key, default=None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, help="FBX with meshes")
    parser.add_argument("project", type=Path, help="new local Unity project directory")
    args = parser.parse_args()
    model = args.model.resolve(strict=True)
    editor = installed_editor()
    if not editor or not editor.is_file():
        parser.error("Set LOKALSTUDIO_UNITY to the local Unity Editor executable.")
    if model.suffix.lower() != ".fbx":
        parser.error("The built-in importer expects an FBX file.")
    project = args.project.resolve()
    project.mkdir(parents=True, exist_ok=False)
    assets = project / "Assets"
    (assets / "Editor").mkdir(parents=True)
    (project / "Packages").mkdir()
    (project / "ProjectSettings").mkdir()
    (project / "Packages/manifest.json").write_text('{"dependencies":{}}', encoding="utf-8")
    # Specify the installed editor version to avoid a migration prompt on the first open.
    version = re.search(r"\d+\.\d+\.\d+[abfp]\d+", str(editor))
    if version:
        (project / "ProjectSettings/ProjectVersion.txt").write_text(
            f"m_EditorVersion: {version.group()}\n", encoding="utf-8")
    shutil.copy2(model, assets / "StudioModel.fbx")
    script = Path(__file__).resolve().parent / "engine-unity/StudioImport.cs"
    shutil.copy2(script, assets / "Editor/StudioImport.cs")
    report = project / "studio-result.json"
    log = project / "studio-unity.log"
    command = [str(editor), "-batchmode", "-nographics", "-silent-crashes", "-quit",
               "-projectPath", str(project), "-executeMethod", "StudioImport.Run",
               "-logFile", str(log), "-upmNoDefaultPackages"]
    print(f"Unity-Import: {project}\nProtokoll: {log}", flush=True)
    process = subprocess.run(command, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if process.returncode or not report.is_file():
        raise SystemExit(f"Unity-Import unbestätigt (Exit {process.returncode}). Details in {log}")
    result = json.loads(report.read_text(encoding="utf-8-sig"))
    if result["triangles"] < 1 or result["renderers"] < 1:
        raise SystemExit(f"Unbrauchbares Importergebnis: {result}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
