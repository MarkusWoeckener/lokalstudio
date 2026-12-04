import bpy, fnmatch, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields

action, p, dest, *extra = sys.argv[sys.argv.index("--") + 1 :]
out = Path(dest)
cfg = plan_fields(json.loads(Path(p).read_text("utf-8-sig")), 'cache')
s = bpy.context.scene
if action == "backen":
    s.frame_set(cfg.get("frame", 1))
    dg = bpy.context.evaluated_depsgraph_get()
    chosen = [
        o
        for o in s.objects
        if o.type == "MESH" and any(fnmatch.fnmatchcase(o.name, pat) for pat in cfg["objekte"])
    ]
    ratio = cfg.get("grob", 0.25)
    if not chosen or not 0 < ratio <= 1:
        raise ValueError("Invalid geometry selection or level of detail.")
    bpy.ops.file.pack_all()
    if bpy.data.libraries or bpy.utils.blend_paths(absolute=True, packed=False):
        raise ValueError("Fully pack the source file first.")
    cols = []
    numbers = {}
    for lod in ("Fein", "Grob"):
        col = bpy.data.collections.new(lod)
        s.collection.children.link(col)
        cols.append(col)
        count = 0
        for src in chosen:
            ev = src.evaluated_get(dg)
            mesh = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=dg)
            ob = bpy.data.objects.new(src.name + " " + lod, mesh)
            col.objects.link(ob)
            ob.matrix_world = ev.matrix_world.copy()
            if lod == "Grob" and len(mesh.polygons) > 12:
                mod = ob.modifiers.new("Reduktion", "DECIMATE")
                mod.ratio = ratio
                bpy.context.view_layer.update()
                reduced = bpy.data.meshes.new_from_object(
                    ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg
                )
                ob.modifiers.clear()
                ob.data = reduced
            ob.data.calc_loop_triangles()
            count += len(ob.data.loop_triangles)
        numbers[lod] = count
    bpy.data.libraries.write(str(out / "baustein.blend"), set(cols), path_remap="ABSOLUTE", compress=True)
    report = dict(
        modus=action, gefrorener_frame=s.frame_current, objekte=[o.name for o in chosen], dreiecke=numbers
    )
else:
    with bpy.data.libraries.load(str(Path(extra[0]) / "baustein.blend"), link=False) as (src, dst):
        dst.collections = ["Fein", "Grob"]
    if any(c is None for c in dst.collections):
        raise RuntimeError("Cache library incomplete")
    for pat in cfg.get("quelle_aus", []):
        matches = [o for o in s.objects if fnmatch.fnmatchcase(o.name, pat)]
        if not matches:
            raise ValueError("Missing source objects: " + pat)
        for o in matches:
            o.hide_render = True
    for i, pos in enumerate(cfg.get("positionen", [[0, 0, 0]])):
        for lod, col in zip(("Fein", "Grob"), dst.collections):
            inst = bpy.data.objects.new(f"Cache {i + 1} {lod}", None)
            s.collection.objects.link(inst)
            inst.instance_type = "COLLECTION"
            inst.instance_collection = col
            inst.location = pos
            for key in cfg["einstellungen"]:
                if key["detail"] not in ("Fein", "Grob"):
                    raise ValueError("Unknown level of detail.")
                inst.hide_render = key["detail"] != lod
                inst.keyframe_insert("hide_render", frame=key["frame"])
    s.frame_set(cfg["einstellungen"][0]["frame"])
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "film.blend"), compress=True)
    report = dict(
        modus=action, instanzen=len(cfg.get("positionen", [[0, 0, 0]])), einstellungen=cfg["einstellungen"]
    )
(out / "geometrie.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf8")
