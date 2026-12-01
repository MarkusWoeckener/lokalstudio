"""Create a two-camera film study in an empty Unity or Unreal project on Windows."""
import argparse
import array
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import wave

from engine_unity import installed_editor
from private_desktop import run
from unreal_render import private_run, render


def study():
    # Coordinates are metres, ordered screen-right, depth, height.
    parts = []
    def add(name, shape, position, size, color, motion=()):
        parts.append(dict(name=name, shape=shape, position=position, size=size,
                          color=color, motion=[dict(frame=f, x=x) for f, x in motion]))
    add("Stage", "cube", [0, 0, -.10], [7, 4, .20], [.19, .23, .31])
    for name, x, facing, color in [
        ("Sender", -1, 1, [.12, .65, .72]), ("Receiver", 1.15, -1, [.79, .27, .22])
    ]:
        head = [.89, .72, .52]
        add(name+"Body", "cube", [x, 0, 1.02], [.52, .34, .72], color)
        add(name+"Head", "sphere", [x, 0, 1.59], [.45, .4, .47], head)
        for index, sign in enumerate((-1, 1)):
            add(name+"Leg"+str(index), "cube", [x+sign*.15, 0, .35], [.17,.22,.70], color)
            add(name+"Eye"+str(index), "sphere", [x+sign*.09, -.175, 1.62],
                [.055,.055,.055], [.035,.038,.05])
        add(name+"Arm", "cube", [x+facing*.32, -.09, 1.18], [.42,.17,.17], color)
        hand = x+facing*.51
        path = [(0,hand),(5,hand),(13,-.38),(18,-.38),(27,hand),(47,hand)] if facing==1 else []
        add(name+"Hand","sphere",[hand,-.09,1.18],[.18,.18,.18],head,path)
    add("Ball","sphere",[-.09,-.09,1.18],[.4,.4,.4],[1,.64,.055],
        [(0,-.09),(18,-.09),(30,.35),(37,.35),(47,.35)])
    return dict(fps=24, length=48, width=640, height=360, cue=13, parts=parts,
                cameras=[dict(start=0, pos=[0,-5.2,1.74], aim=[0,0,1.0], fov=34,
                              reaction=[dict(frame=f,x=x) for f,x in
                                        [(0,0),(18,0),(19,.045),(20,-.025),(21,.012),(23,0),(27,0)]]),
                         dict(start=28,pos=[.92,-3.45,1.55],aim=[.22,0,1.12],fov=32)])


def soundtrack(path, scene):
    rate = 48000
    signal = array.array("h")
    for sample in range(rate * scene["length"] // scene["fps"]):
        t = sample/rate - scene["cue"]/scene["fps"]
        value = 0 if t < 0 else math.exp(-12*t) * (
            .52*math.sin(2*math.pi*560*t) + .22*math.sin(2*math.pi*1130*t))
        signal.append(round(value*32767))
    with wave.open(str(path), "wb") as wav:
        wav.setparams((1, 2, rate, 0, "NONE", ""))
        wav.writeframes(signal.tobytes())


def unity(target, editor, scripts):
    assets = target/"Assets"
    (assets/"Editor").mkdir(parents=True)
    (assets/"Resources").mkdir()
    (target/"Packages").mkdir()
    (target/"ProjectSettings").mkdir()
    modules = {f"com.unity.modules.{name}":"1.0.0" for name in ("audio","physics","imageconversion","jsonserialize")}
    (target/"Packages/manifest.json").write_text(json.dumps(dict(dependencies=modules)))
    version = re.search(r"\d+\.\d+\.\d+[abfp]\d+", str(editor))
    if version:
        (target/"ProjectSettings/ProjectVersion.txt").write_text("m_EditorVersion: "+version.group()+"\n")
    shutil.copyfile(target/"score.json", assets/"Resources/score.json")
    shutil.copyfile(target/"cue.wav", assets/"Resources/cue.wav")
    if (target/"StudioProp.fbx").is_file():
        shutil.copyfile(target/"StudioProp.fbx",assets/"Resources/StudioProp.fbx")
    shutil.copyfile(scripts/"engine-unity/StudioEncounter.cs",assets/"StudioEncounter.cs")
    shutil.copyfile(scripts/"engine-unity/StudioBuild.cs",assets/"Editor/StudioBuild.cs")
    flags = ["-batchmode","-nographics","-silent-crashes","-quit","-upmNoDefaultPackages",
             "-projectPath",target,"-executeMethod","StudioBuild.Run","-logFile",target/"build.log"]
    player = target/"Player/Encounter.exe"
    if run(editor,flags,target) or not player.is_file():
        raise RuntimeError(f"Unity-Build fehlgeschlagen: {target/'build.log'}")
    capture = ["-batchmode","-screen-fullscreen","0","-screen-width","640","-screen-height","360",
               "-studio-capture",target/"frames","-logFile",target/"player.log"]
    if run(player,capture,target):
        raise RuntimeError(f"Unity-Player fehlgeschlagen: {target/'player.log'}")


def unreal(target, editor, scripts):
    project = target/"Encounter.uproject"
    plugins = ["MovieRenderPipeline","PythonScriptPlugin","SequencerScripting","EditorScriptingUtilities"]
    project.write_text(json.dumps(dict(FileVersion=3, Plugins=[dict(Name=p,Enabled=True) for p in plugins])))
    (target/"Config").mkdir()
    (target/"Config/DefaultEngine.ini").write_text(
        "[/Script/EngineSettings.GameMapsSettings]\nGameDefaultMap=/Engine/Maps/Entry\n"
        "EditorStartupMap=/Engine/Maps/Entry\n[/Script/Engine.RendererSettings]\n"
        "r.AllowStaticLighting=False\nr.DynamicGlobalIlluminationMethod=0\nr.ReflectionMethod=0\n"
        "r.RayTracing=False\nr.Shadow.Virtual.Enable=0\nr.Nanite.ProjectEnabled=False\n"
        "r.DefaultFeature.AutoExposure=False\nr.DefaultFeature.MotionBlur=False\nr.AntiAliasingMethod=1\n")
    script = scripts/"unreal_encounter_assets.py"
    if private_run(editor,["-run=pythonscript","-script="+str(script),"-nullrhi"],project,target/"build.log"):
        raise RuntimeError(f"Unreal-Aufbau fehlgeschlagen: {target/'build.log'}")
    if not (target/"Content/Film/PNG.uasset").is_file():
        raise RuntimeError(f"Unreal-Preset fehlt: {target/'build.log'}")
    if render(editor,project,"/Game/Film/Set","/Game/Film/Clip.Clip","/Game/Film/PNG.PNG",target/"render.log"):
        raise RuntimeError(f"Unreal-Render fehlgeschlagen: {target/'render.log'}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",choices=["unity","unreal"])
    parser.add_argument("directory",type=Path,help="New project directory")
    parser.add_argument("--editor",type=Path)
    parser.add_argument("--score",type=Path,help="Use an edited score.json from an earlier run")
    parser.add_argument("--prop",type=Path,help="Replace Ball with a centred, one-metre Blender FBX mesh")
    parser.add_argument("--ffmpeg",type=Path,required=True)
    args=parser.parse_args()
    editor=args.editor or (installed_editor() if args.engine=="unity" else None)
    if not editor or not editor.is_file():
        parser.error("Pass --editor with the installed engine executable.")
    ffmpeg=args.ffmpeg.resolve(strict=True)
    target=args.directory.resolve()
    scene=json.loads(args.score.read_text(encoding="utf-8")) if args.score else study()
    target.mkdir(parents=True,exist_ok=False)
    (target/"score.json").write_text(json.dumps(scene,indent=2),encoding="utf-8")
    if args.prop:
        source=args.prop.resolve(strict=True)
        if source.suffix.lower()!=".fbx":
            parser.error("--prop expects FBX")
        shutil.copyfile(source,target/"StudioProp.fbx")
    soundtrack(target/"cue.wav",scene)
    build = unity if args.engine == "unity" else unreal
    build(target,editor.resolve(),Path(__file__).resolve().parent)
    frames=target/"frames"
    if any(not (frames/f"clip_{i:04}.png").is_file() for i in range(scene["length"])):
        raise RuntimeError(f"Bildfolge unvollständig: {frames}")
    subprocess.run([str(ffmpeg),"-hide_banner","-loglevel","error","-n","-framerate",str(scene["fps"]),
        "-i",str(frames/"clip_%04d.png"),"-i",str(target/"cue.wav"),"-c:v","libx264",
        "-pix_fmt","yuv420p","-c:a","aac","-shortest",str(target/"Encounter.mp4")],check=True)


if __name__=="__main__":
    main()
