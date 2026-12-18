"""Bake diffuse indirect light onto a UV-mapped receiver using Blender Cycles."""
import argparse
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
try:
    from render_device import RenderDevice
except ImportError:  # A project copy of web/ has no scripts folder beside it.
    RenderDevice = None


def demo_receiver():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Outdoor")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.32, 0.45, 0.7, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    for y in [-1.05, 1.05]:
        bpy.ops.mesh.primitive_cube_add(size=1, location=(0, y, 0.76))
        pillar = bpy.context.object
        pillar.dimensions = (0.42, 0.52, 1.52)
        material = bpy.data.materials.new("Stein")
        material.diffuse_color = (0.32, 0.38, 0.45, 1)
        pillar.data.materials.append(material)
    bpy.ops.object.light_add(type="AREA", location=(-2.5, -4.0, 5))
    lamp = bpy.context.object
    lamp.rotation_euler = (-lamp.location).to_track_quat("-Z", "Y").to_euler()
    lamp.data.energy = 2000
    lamp.data.shape = "DISK"
    lamp.data.size = 3
    bpy.ops.mesh.primitive_plane_add(size=1)
    receiver = bpy.context.object
    receiver.dimensions = (8, 6, 0)
    return receiver


def bake(obj, output, size, samples, passes, denoise=False):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    image = bpy.data.images.new("Diffuse irradiance", size, size, alpha=False)
    image.colorspace_settings.name = "Non-Color"
    if not obj.data.materials:
        obj.data.materials.append(bpy.data.materials.new("Empfänger"))
    for slot in obj.material_slots:
        if not slot.material:
            slot.material = bpy.data.materials.new("Empfänger")
        material = slot.material
        material.use_nodes = True
        texture = material.node_tree.nodes.new("ShaderNodeTexImage")
        texture.image = image
        material.node_tree.nodes.active = texture

    def operation():
        return bpy.ops.object.bake(type="DIFFUSE", pass_filter=passes, margin=2)

    if RenderDevice:
        RenderDevice().run(scene, operation, size * size * samples)
    else:
        operation()
    if denoise:
        import numpy as np
        pixels=np.empty(size*size*4,dtype=np.float32)
        image.pixels.foreach_get(pixels)
        values=pixels.reshape(size,size,4)
        padded=np.pad(values,((1,1),(1,1),(0,0)),mode="edge")
        window=np.lib.stride_tricks.sliding_window_view(padded,(3,3),axis=(0,1))
        image.pixels.foreach_set(np.median(window,axis=(-1,-2)).ravel())
    output.parent.mkdir(parents=True, exist_ok=True)
    image.filepath_raw = str(output.resolve())
    image.file_format = "PNG"
    image.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--object", help="Mesh in the loaded .blend; by default build the waterwheel floor")
    parser.add_argument("--size", type=int, default=128)
    parser.add_argument("--samples", type=int, default=48)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.size < 1 or args.samples < 1 or args.output.suffix.lower() != ".png" or args.output.exists():
        parser.error("Choose a new PNG file, a positive resolution and a positive sample count.")
    obj = bpy.data.objects.get(args.object) if args.object else demo_receiver()
    if obj is None or obj.type != "MESH" or not obj.data.uv_layers.active:
        parser.error("Receiver must be a mesh with a non-overlapping active UV map.")
    bake(obj,args.output,args.size,args.samples,{"INDIRECT"})


if __name__ == "__main__":
    main()
