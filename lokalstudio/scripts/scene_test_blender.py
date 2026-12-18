import json, sys, time
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from plan_fields import plan_fields
from render_device import RenderDevice
from scene_names import matches

p, out = map(Path, sys.argv[-2:])
cfg = plan_fields(json.loads(p.read_text("utf-8-sig")), 'lighting')
s = bpy.context.scene
report = []
device = RenderDevice(images=len(cfg.get("varianten", [])) + 1)
original = {o.name: o.hide_render for o in s.objects}
ee = s.eevee
base_vol = ee.volumetric_samples
base_trace = ee.use_raytracing
base_range = (ee.use_volume_custom_range, ee.volumetric_end)
glass = [
    (m, m.use_raytrace_refraction)
    for m in bpy.data.materials
    if m.use_nodes
    and any(
        n.type == "BSDF_PRINCIPLED" and n.inputs["Transmission Weight"].default_value > 0
        for n in m.node_tree.nodes
    )
]


def find(pattern):
    names = sorted(o.name for o in s.objects if matches(o.name, pattern))
    if not names:
        raise ValueError("No matching object: " + pattern)
    return names


def draw(name, disabled, settings):
    for n, h in original.items():
        s.objects[n].hide_render = h or n in disabled
    s.frame_set(settings.get("frame", cfg.get("frame", 1)))
    s.render.engine = settings.get("engine", cfg.get("engine", "CYCLES"))
    s.cycles.samples = settings.get("samples", cfg.get("samples", 4))
    s.render.resolution_percentage = cfg.get("skala", 50)
    ee.volumetric_samples = settings.get("volumetric_samples", base_vol)
    ee.use_raytracing = settings.get("raytracing", base_trace)
    for material, original_refraction in glass:
        material.use_raytrace_refraction = settings.get("brechung", original_refraction)
    ee.use_volume_custom_range = "volumen_bis_m" in settings or base_range[0]
    ee.volumetric_end = settings.get("volumen_bis_m", base_range[1])
    s.render.filepath = str(out / (name + ".png"))
    start = time.perf_counter()
    device.render(s)
    report.append(
        dict(
            name=name,
            datei=name + ".png",
            aus=sorted(disabled),
            sekunden=round(time.perf_counter() - start, 4),
            engine=s.render.engine,
            device=device.report if s.render.engine == "CYCLES" else None,
            bild=s.frame_current,
        )
    )


for i, variant in enumerate(cfg.get("varianten", []), 1):
    if not variant["name"].isidentifier():
        raise ValueError("Invalid variant name")
    hidden = {n for pat in variant.get("aus", []) for n in find(pat)}
    draw(variant["name"], hidden, variant)
if "halbieren" in cfg:
    root = sorted({n for pat in cfg["halbieren"] for n in find(pat)})

    def bisect(names, depth, label):
        draw(label, names, {})
        if depth and len(names) > 1:
            half = len(names) // 2
            bisect(names[:half], depth - 1, label + "A")
            bisect(names[half:], depth - 1, label + "B")

    draw("gruppenbasis", [], {})
    bisect(root, cfg.get("tiefe", 1), "gruppe")
(out / "measurement.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), "utf8")
