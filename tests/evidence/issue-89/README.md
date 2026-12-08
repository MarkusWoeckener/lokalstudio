# A deep groove between two facing walls

![Matched raking-light views of the groove wall (top) and its flat neighbor (bottom). The source has a single vertical groove on the top wall. The uniform bake moves it to the bottom wall. The cage bake puts it back on the top wall and leaves the bottom wall flat.](comparison.png)

The two inner surfaces in [channel.blend](channel.blend) are 0.032 Blender units apart. The formed sheet has a groove 0.044 units deep. Both bakes used the same target, sculpt, 512-pixel atlas size and ray distance of 0.16. Uniform projection started 0.08 units outside the target. The edited cage started 0.004–0.008 units into the gap.

The [acceptance test](../../blender_relief_cage.py) ran both commands through the installed skill in background Blender 5.3.0, reimported each GLB and rendered the same view of each inner surface under raking light. The camera sits in the gap. Cast shadows were disabled on all three models so the facing wall could be inspected.

The [cage GLB](cage.glb) retained at least 97% of the source groove contrast across 16 consecutive height bands. On the flat wall, the maximum brightness spread in the groove region was 0.676 for the [uniform GLB](uniform.glb), 0.003 for the cage GLB and 0.002 for the source, on a 0–1 scale. [Full measurements](measurements.json)

To repeat from the project directory, use a new output directory for each bake:

```powershell
python "$skill/scripts/bake_asset.py" channel.blend Walls uniform --detail-source Sculpt --ray-distance 0.16 --size 512
python "$skill/scripts/bake_asset.py" channel.blend Walls cage --detail-source Sculpt --ray-distance 0.16 --size 512 --cage "Projection cage"
```
