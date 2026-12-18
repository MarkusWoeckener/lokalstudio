"""Bake a web layout on independent workers. --partition I/N assigns disjoint jobs to machines."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def worker(args):
    import bpy
    from mathutils import Vector
    sys.path.insert(0,str(Path(__file__).parent))
    from bake_light import bake
    layout=json.loads(args.layout.read_text())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    receivers={}
    for part in layout["meshes"]:
        mesh=bpy.data.meshes.new(part["name"])
        mesh.from_pydata(part["positions"],[],part["faces"])
        mesh.update()
        obj=bpy.data.objects.new(part["name"],mesh)
        scene.collection.objects.link(obj)
        material=bpy.data.materials.new(part["name"])
        material.diffuse_color=(*part["color"],1)
        mesh.materials.append(material)
        if part["receiver"]:
            uv=mesh.uv_layers.new()
            for loop in mesh.loops:
                uv.data[loop.index].uv=part["uv"][loop.vertex_index]
            receivers[part["name"]]=obj
    def xyz(p):
        return Vector((p[0],-p[2],p[1]))
    name,source=args.job.rsplit("-",1)
    scene.world=bpy.data.worlds.new("Sky")
    scene.world.use_nodes=True
    bg=scene.world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value=(.62,.75,1,1)
    bg.inputs["Strength"].default_value=.13 if source=="day" else 0.
    if source=="day":
        bpy.ops.object.light_add(type="SUN",location=xyz(layout["sun"]["position"]))
        light=bpy.context.object
        light.rotation_euler=(xyz(layout["sun"]["target"])-light.location).to_track_quat("-Z","Y").to_euler()
        light.data.energy=1.7
        light.data.color=(1,.84,.64)
    else:
        bpy.ops.object.light_add(type="POINT",location=xyz(layout["lamp"]))
        bpy.context.object.data.energy=125
        bpy.context.object.data.color=(1,.69,.41)
    bake(receivers[name],args.output,args.size,args.samples,{"DIRECT","INDIRECT"},denoise=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("layout",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--blender",default="blender")
    p.add_argument("--size",type=int,default=128)
    p.add_argument("--samples",type=int,default=32)
    p.add_argument("--workers",type=int,default=2)
    p.add_argument("--partition",default="1/1")
    p.add_argument("--job",help=argparse.SUPPRESS)
    args=p.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else None)
    if min(args.size,args.samples,args.workers)<1:p.error("Use positive settings.")
    if args.job:return worker(args)
    args.output.mkdir(parents=True,exist_ok=True)
    layout=args.layout.read_bytes()
    version=subprocess.check_output([args.blender,"--version"]).splitlines()[0]
    signature=digest(layout+Path(__file__).read_bytes()+Path(__file__).with_name("bake_light.py").read_bytes()
                     +version+str((args.size,args.samples)).encode())
    tasks=[m["name"]+"-"+source for m in json.loads(layout)["meshes"] if m["receiver"] for source in ("day","lamp")]
    index,total=map(int,args.partition.split("/"))
    if not 1<=index<=total:p.error("Specify the partition as 1/N through N/N.")
    tasks=tasks[index-1::total]
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
    try:
        from blender_launch import threads
        share=threads(max(1,min(args.workers,len(tasks))))
    except ImportError:  # A project copy of web/ has no scripts folder beside it.
        share=1
    def run(job):
        target=args.output/(job+".png")
        receipt=target.with_suffix(".json")
        if receipt.exists() and target.exists():
            entry=json.loads(receipt.read_text())
            if entry=={"signature":signature,"sha256":digest(target.read_bytes())}:return job,"reused"
        with tempfile.TemporaryDirectory(dir=args.output) as tmp:
            out=Path(tmp)/(job+".png")
            cmd=[args.blender,"--background","--factory-startup","--threads",str(share),"--python-exit-code","1",
                 "--python",str(Path(__file__).resolve()),"--",str(args.layout.resolve()),str(out.resolve()),
                 "--size",str(args.size),"--samples",str(args.samples),"--job",job]
            proc=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            if proc.returncode or not out.exists():raise RuntimeError(proc.stdout[-2000:].decode(errors="replace"))
            stamp=out.with_suffix(".json")
            stamp.write_text(json.dumps({"signature":signature,"sha256":digest(out.read_bytes())}))
            os.replace(out,target);os.replace(stamp,receipt)
        return job,"baked"
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        print(json.dumps(dict(pool.map(run,tasks))))


if __name__=="__main__":
    main()
