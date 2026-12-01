"""Apply the calibrated pinhole camera and check Blender's actual projection."""
import hashlib
import json
import sys
from pathlib import Path
import bpy
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

dest=Path(sys.argv[-1])
file=dest/'kamera.json'
data=json.loads(file.read_text(encoding='utf-8'))
w,h=data['bildgroesse']
s=bpy.context.scene
cd=bpy.data.cameras.new('Fotokamera'); cam=bpy.data.objects.new('Fotokamera',cd)
s.collection.objects.link(cam); s.camera=cam
cd.type='PERSP'; cd.sensor_fit='HORIZONTAL'; cd.sensor_width=36
cd.lens=data['brennweite_px']*cd.sensor_width/w
cam.matrix_world=Matrix(data['matrix_world'])
for marker in s.timeline_markers:
    if marker.camera: marker.camera=None
r=s.render; r.resolution_x=w; r.resolution_y=h; r.resolution_percentage=100
r.pixel_aspect_x=r.pixel_aspect_y=1; r.use_border=False; r.use_multiview=False
r.use_sequencer=False; r.use_compositing=False
dist=[-(cam.matrix_world.inverted()@Vector(v['xyz'])).z for v in data['points']]
cd.clip_start=min(.01,min(dist)/10); cd.clip_end=max(cd.clip_end,10*max(dist))
bpy.context.view_layer.update()
errors=[]
for row in data['points']:
    uv=world_to_camera_view(s,cam,Vector(row['xyz']))
    xy=Vector((uv.x*w-.5,(1-uv.y)*h-.5))
    errors.append((xy-Vector(row['projiziert_px'])).length)
if max(errors)>.05: raise ValueError(f"Blender-Projektion weicht um {max(errors):.3f} px ab.")
data['blender_projektionsdifferenz_max_px']=max(errors)
r.image_settings.file_format='PNG'
bpy.ops.file.make_paths_absolute()
r.filepath='//modell.png'
bpy.ops.wm.save_as_mainfile(filepath=str(dest/'fotokamera.blend'),compress=True,relative_remap=False)
r.filepath=str(dest/'modell.png')
bpy.ops.render.render(write_still=True)
with (dest/'modell.png').open('rb') as rendered:
    data['render_sha256']=hashlib.file_digest(rendered,'sha256').hexdigest()
file.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
