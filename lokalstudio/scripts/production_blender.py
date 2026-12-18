"""Internal Blender-side operations used by production.py."""
import argparse
import json
from pathlib import Path
import sys
import time
from statistics import median

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_device import RenderDevice


def variants(args):
    scene = bpy.context.scene
    scene.frame_set(args.frame)
    camera = scene.camera
    if camera is None:
        raise ValueError("The scene requires an active camera.")
    if args.field == "brennweite" and camera.data.type != "PERSP":
        raise ValueError("Focal length comparison requires a perspective camera.")
    if args.field == "samples" and scene.render.engine != "CYCLES":
        raise ValueError("Sample comparison requires Cycles.")
    scene.render.resolution_percentage = args.scale
    scene.render.image_settings.file_format = "PNG"
    scene.render.use_file_extension = True
    device = RenderDevice(images=len(args.values))
    runs = []
    for index, value in enumerate(args.values, 1):
        if args.field == "brennweite" and 1 <= value <= 5000:
            camera.data.lens = value
        elif args.field == "belichtung" and -10 <= value <= 10:
            scene.view_settings.exposure = value
        elif args.field == "samples" and 1 <= value <= 4096 and value.is_integer():
            scene.cycles.samples = int(value)
        else:
            raise ValueError(f"Invalid value for {args.field}: {value}")
        bpy.context.view_layer.update()
        image = args.output / f"variante-{index:02d}.png"
        scene.render.filepath = str(image)
        start = time.perf_counter()
        device.render(scene)
        runs.append({"wert": value, "datei": image.name, "sekunden": round(time.perf_counter()-start, 4),
                     "kamera": camera.name, "brennweite_mm": camera.data.lens,
                     "sensorbreite_mm": camera.data.sensor_width, "belichtung_ev": scene.view_settings.exposure,
                     "samples": scene.cycles.samples if scene.render.engine == "CYCLES" else None})
    return {"szene": bpy.data.filepath, "blender": bpy.app.version_string, "engine": scene.render.engine, "device": device.report,
            "bild": args.frame, "aufloesung_prozent": args.scale, "variiert": args.field, "laeufe": runs}


def portable(args):
    bpy.ops.file.pack_all()
    if bpy.data.libraries:
        # A packed linked .blend may itself have unresolved sidecars.
        raise ValueError("Make linked Blender libraries local before creating a single-file package.")
    dest = args.output / "scene.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(dest), copy=True, compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(dest), load_ui=False, use_scripts=False)
    # Blender also reports its own default brush asset in freshly created scenes. Compare the end of the
    # path: behind a linked folder, such as /var on macOS, Blender resolves the rest incorrectly.
    brushes = Path(bpy.utils.system_resource("DATAFILES", path="assets/brushes")).resolve()
    external = sorted({path for path in bpy.utils.blend_paths(absolute=True, packed=False)
                       if not (Path(path).parts[-4:-1] == brushes.parts[-3:] and (brushes / Path(path).name).is_file())})
    if external:
        raise ValueError("External data still present (such as video or cache): " + ", ".join(external))
    scene = bpy.context.scene
    cam = scene.camera
    if cam is None:
        raise ValueError("The render package needs an active camera.")
    return {"datei": dest.name, "blender": bpy.app.version_string, "engine": scene.render.engine,
            "kamera": cam.name, "start": scene.frame_start, "ende": scene.frame_end,
            "fps": scene.render.fps / scene.render.fps_base,
            "eingebettete_bilder": [i.name for i in bpy.data.images if i.packed_files],
            "externe_pfade_nach_neuladen": external}


def benchmark(args):
    scene = bpy.context.scene
    if args.frame is not None:
        scene.frame_set(args.frame)
    if not scene.camera:
        raise ValueError("The render timing test needs an active camera.")
    render = scene.render
    render.resolution_percentage = args.scale
    render.image_settings.file_format = "PNG"
    settings = []
    skipped = []
    def add(label, owner, prop, value):
        if owner is None or not hasattr(owner, prop) or getattr(owner,prop)==value:
            skipped.append(label)
        else:
            settings.append((label,owner,prop,getattr(owner,prop),value))
    if render.engine == "CYCLES":
        c = scene.cycles
        add("Half the samples",c,"samples",max(1,c.samples//2))
        add("Denoising off",c,"use_denoising",False)
        add("Indirect light paths off",c,"max_bounces",0)
    elif "EEVEE" in render.engine:
        ee = getattr(scene,"eevee",None)
        samples = getattr(ee,"taa_render_samples",0)
        add("Half the samples",ee,"taa_render_samples",max(1,samples//2))
        add("Ray tracing off",ee,"use_raytracing",False)
        add("Shadows off",ee,"use_shadows",False)
    else:
        raise ValueError(f"The render timing test supports Cycles and EEVEE. Active engine: {render.engine}")
    add("Motion blur off",render,"use_motion_blur",False)
    if not settings:
        raise ValueError("None of the supported settings are active in this scene.")
    device = RenderDevice(images=2 * args.repeats * len(settings))
    def timed(filename):
        render.filepath = str(args.output/filename)
        bpy.context.view_layer.update()
        start = time.perf_counter()
        device.render(scene)
        return time.perf_counter()-start
    warm = timed("basis.png")
    results = []
    for idx,(label,owner,prop,base,change) in enumerate(settings):
        pairs=[]
        filename=f"pruefung-{idx+1:02d}.png"
        try:
            for rep in range(args.repeats):
                order=["basis","variante"] if (idx+rep)%2==0 else ["variante","basis"]
                pair={"reihenfolge":order}
                for mode in order:
                    setattr(owner,prop,base if mode=="basis" else change)
                    pair[mode]=timed("basis.png" if mode=="basis" else filename)
                pairs.append(pair)
        finally:
            setattr(owner,prop,base)
        diffs=[p["basis"]-p["variante"] for p in pairs]
        results.append(dict(name=label,feld=prop,basiswert=base,testwert=change,datei=filename,
                            paare=pairs,differenz_s=median(diffs),
                            prozent=median([100*d/p["basis"] for p,d in zip(pairs,diffs)]),
                            richtung="faster in every pair" if min(diffs)>0 else
                            "slower in every pair" if max(diffs)<0 else "no consistent speed difference"))
    return dict(szene=bpy.data.filepath, engine=render.engine, blender=bpy.app.version_string, device=device.report,
                bild=scene.frame_current,kamera=scene.camera.name,aufwaermen_s=warm,
                aufloesung_px=[render.resolution_x*args.scale//100,render.resolution_y*args.scale//100],
                skala=args.scale,wiederholungen=args.repeats,inaktiv_oder_nicht_verfuegbar=skipped,
                vergleich=sorted(results,key=lambda row:-row["differenz_s"]))


parser = argparse.ArgumentParser()
parser.add_argument("operation", choices=["varianten", "packen", "renderzeiten"])
parser.add_argument("output", type=Path)
parser.add_argument("--field")
parser.add_argument("--frame", type=int)
parser.add_argument("--scale", type=int)
parser.add_argument("--values", type=float, nargs="+")
parser.add_argument("--repeats", type=int)
args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
data = {"varianten":variants,"packen":portable,"renderzeiten":benchmark}[args.operation](args)
(args.output / "report.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
