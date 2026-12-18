# Pose figures, mount props, fit garments and grow hair

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Pose a humanoid body

Run the installed tool from the project folder with a new output directory:

```powershell
python "$skill/scripts/run_tool.py" model-builder body-poses standing.blend body-plan.json posed
```

The [practice sculpt](examples/body-poses/standing.blend) and [complete example plan](examples/body-poses/plan.json) use a standing A-pose. For your own project, set `body` to the mesh name in the active scene. The tool takes the evaluated sculpt at the saved frame, including its modifiers. Supply world coordinates in Blender units with Z up, the face toward −Y and anatomical left toward +X. Place hip, knee, ankle, toe, shoulder, elbow, wrist and hand landmarks on each side. The wrist starts the hand bone and the hand point ends it near the knuckles. Keep the limbs separated in the source pose.

Open `posed/model.blend`. The new **Body poses** scene contains the skinned mesh and armature. Frame 1 is **Standing**, frame 2 is **Seated**. Select the armature in Pose Mode to edit the keyed joints. Use Weight Paint on the body to refine a particular sculpt.

The tool reopens the file and renders both poses from the same front and oblique cameras. In `findings.json`, `neutral_max_distance` measures the greatest distance between corresponding standing and sculpt vertices. It must be within `neutral_tolerance` in Blender units. The copied surface retains the source topology.

Set `joint_radii` wide enough to cover the joint surface. Each region comprises the rest polygons whose centers lie within its radius. The volume check closes that surface patch to the moving joint pivot, then compares its enclosed volume with the same patch at rest. A `volume_tolerance` of 0.20 accepts a volume ratio from 0.80 to 1.20. If any evaluated pose triangle falls to or below `min_face_area_ratio` of its original area, the report lists its polygon index under the affected joint or under `other_collapsed_faces`. A failed tolerance keeps the file, views and report and returns exit code 2.

## Mount a prop on a hand anchor

`python "$skill/scripts/run_tool.py" model-builder grip source.blend griff.json work/montiert` copies the meshes evaluated at the selected frame into a shared grip coordinate system. The output hides the original objects. The mounted prop follows the animated hand anchor.

~~~json
{"name":"Instrument grip","objects":["Meter"],"hand_anchor":"HandAnchor","frame":1,
 "origin":[0.7,0.4,0.36],"forward":[1,0,0],"up":[0,0,1]}
~~~

`objects` lists the prop's scene objects and `hand_anchor` names the anchor. Specify the original prop's origin (`origin`), forward (`forward`) and up (`up`) directions in world coordinates. At the anchor, +Y is forward and +Z is up. Adjust the target frame relative to the anchor with `anchor_forward` (anchor forward), `anchor_up` (anchor up) and `offset`. The third axis completes a right-handed frame. The copied meshes retain their bind-frame shape. For an animated skeleton, bind an unscaled object anchor to the hand bone.

## Add folds to an existing garment mesh

`python "$skill/scripts/run_tool.py" model-builder fold figur.blend stoff.json work/stoff` adds a relative shape key to the named geometry. A value of 0 shows the original shape and 1 applies the full displacement. Use optional vertex-group weights to restrict its influence, for example to pin the waistband.

~~~json
{"object":"Apron","group":"Fabric","travel_direction":[1,0,0],"displacement_direction":[0,0,1],
 "amplitude_m":0.012,"wavelength_m":0.08,"phase_degrees":0}
~~~

Enter the mesh name in `object` and the vertex group in `group`. Wave travel (`travel_direction`) and displacement (`displacement_direction`) are perpendicular world directions. Amplitude and wavelength (`wavelength_m`) are in meters and phase (`phase_degrees`) in degrees. The source mesh needs enough vertices along the wave. Use the [fit and collision check](mesh-fitting.md) to measure the new surface against the body and other layers.

## Drape a garment under gravity

Position a single-layer garment around a closed body with outward-facing normals. Save the scene at the desired pose. Use the scene's real-world scale (one Blender unit is one metre in a unitless scene). Paint the pin group at the waist, shoulders or another attachment. Weight 1 holds a vertex in place. Intermediate weights let the cloth yield under gravity. Vertices with zero weight or no group assignment hang freely.

~~~json
{"body":"Dress form","garment":"Skirt","pin_group":"Waist","bending_stiffness":0.1}
~~~

Run `python "$skill/scripts/run_tool.py" model-builder drape cut.blend soft.json result` with a new output folder. The names select objects in the active view layer. Choose a local garment object. Blender simulates its evaluated mesh against the body's current pose. Increasing angular bending stiffness makes the fabric resist folding. The [skirt example](examples/skirt-drape/README.md) includes the cut, two stiffness settings and both editable results.

Open `result/model.blend`, select the garment and enter Edit Mode to adjust the settled vertices. In this scene copy, the garment's evaluated shape and modifiers have been baked into the mesh. `findings.json` reports the quality, the total and solver time in seconds, whether the cloth settled, the frame count, residual motion, the largest edge stretch against the cut (`max_stretch_percent`), the smallest distance from a garment vertex to the body (`min_body_gap_mm`) and body penetration. The 0.1 mm drift limit applies to full-weight anchors. With no full-weight anchors, `max_pin_drift_mm` is `null`. Exit code 2 keeps the candidate for inspection when settling, pin drift or penetration misses tolerance.

### Choose the drape quality

Add `--quality preview`, `--quality final` or a `"quality"` entry in the plan. The option overrides the plan. Without either the command uses `standard`.

- **`preview`** uses fewer solver steps and a looser settling rule. Use it to compare cuts, pin groups or bending stiffness and to check the silhouette before a longer run. It reports `"preview": true` and `checks_passed`, but `bestanden` stays `false` and the exit code is 2, so a preview never counts as the finished garment. Its stretch values run higher than the final cloth.
- **`standard`** is the default for most finished garments.
- **`final`** doubles the solver steps, adds collision iterations and waits longer for the cloth to settle. Use it for the delivered garment, close-ups and stills, or when the standard result shows stretch or settles poorly.

On the [skirt example](examples/skirt-drape/README.md) in Blender 5.3.1 the soft skirt took 3.1 s in preview, 10.2 s in standard and 27 s in final. The firm skirt took 2.0, 4.0 and 10.5 s. Compared with a run at four times the standard steps, the firm skirt deviated by 0.4 mm on average in final and 1.1 mm in standard. Previews lay on average 3.5 mm (firm) and 7.6 mm (soft) from the final shape. Soft fabric forms different folds at each quality, so judge its folds only in the final run.

## Grow a hairstyle from guide strands

Make a mesh patch for the area where hair grows. Parent it to the head object or head bone so it moves as a rigid surface. In a single 3D Curve object, draw open Poly or Bézier splines from root to tip. Place the first point of each spline at a distinct position on the patch. The guides set the resting directions and lengths. Their active material supplies the hair colour.

Save this plan as `hair.json`, substituting your object names and strand count per square centimetre. For a still hairstyle, omit `simulate` or set it to `false`.

For a part, split the scalp mesh along the part into disconnected islands within the same object. The borders can touch, but each side needs its own vertices. Place at least one guide root inside each island and add `"part_by_islands": true` to the plan. Each strand then blends up to three nearby guides on its own island. Omit the option to blend across the whole patch. [Same-camera comparison and measured tip offsets](examples/guide-hair/README.md#part-the-scalp)

```json
{"scalp": "Scalp", "guides": "Tail guides", "density_per_cm2": 48, "simulate": true}
```

```powershell
python "$skill/scripts/run_tool.py" model-builder hair head.blend hair.json result
```

Open `result/model.blend`. Each guide supplies one root projected onto the patch. The remaining roots are distributed by surface area. Nearby guides blend their shapes. Static generation uses the current frame. For motion, set the scene's frame range to the head animation, beginning in the resting style. The command bakes damped spring motion into shape keys with increasing influence toward the tips. Playback works without an external cache. This model follows rigid head motion and omits body and strand collisions.

To revise a section, reveal the guide object using its eye icon in the Outliner and edit a guide in the saved scene, save the file and repeat the command with that file as input and a fresh output folder. It replaces the generated hair for that scalp and guide pair. Regenerate after changing the head animation or frame rate. [Editable ponytail and playback measurements](examples/guide-hair/README.md)
