# Technical models, grip mounting and GLB round-trip checks

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Export parts for 3D printing

Save the visible mesh objects in their assembled positions in the project scene. In `print.json`, give each object's requested outside size in world X, Y, Z order. Set the dimensional tolerance, minimum wall thickness and minimum gap for each mating pair from the project. All values are in millimetres. Omit `joints` for a single part.

```json
{
  "parts": {"Socket": [20, 20, 10], "Pin": [15, 15, 10]},
  "dimension_tolerance_mm": 0.02,
  "min_wall_mm": 1.2,
  "joints": [{"parts": ["Socket", "Pin"], "min_clearance_mm": 0.4}]
}
```

Run this in your project folder with a new output directory.

```powershell
python "$skill/scripts/run_tool.py" model-builder print-export assembly.blend print.json print-output
```

Each binary STL contains one evaluated part at its saved world position. The export converts the scene's unit scale to millimetres. Select millimetres when opening the files in a slicer. The requested dimensions are acceptance limits, so a wrong-size model remains visible in the report.

Open `print-output/findings.json` for the file and SHA-256 of each named part. The tool reimports each STL into an empty project before measuring outside dimensions and checking that every triangle edge has an oppositely wound neighbour. On closed parts it measures the smallest distance along a triangle's inward normal across the overlapping area of an opposing triangle. Pointed edges can taper to zero. An open part has no verified thickness. For joints the report gives the closest surface distance in assembly position, with zero clearance for interference. A failed geometry check keeps the STLs and report and returns exit code 2.

## Pose a humanoid body

Run the installed tool from the project folder with a new output directory:

```powershell
python "$skill/scripts/run_tool.py" model-builder body-poses standing.blend body-plan.json posed
```

The [practice sculpt](../examples/body-poses/standing.blend) and [complete example plan](../examples/body-poses/plan.json) use a standing A-pose. For your own project, set `body` to the mesh name in the active scene. The tool takes the evaluated sculpt at the saved frame, including its modifiers. Supply world coordinates in Blender units with Z up, the face toward −Y and anatomical left toward +X. Place hip, knee, ankle, toe, shoulder, elbow, wrist and hand landmarks on each side. The wrist starts the hand bone and the hand point ends it near the knuckles. Keep the limbs separated in the source pose.

Open `posed/modell.blend`. The new **Body poses** scene contains the skinned mesh and armature. Frame 1 is **Standing**, frame 2 is **Seated**. Select the armature in Pose Mode to edit the keyed joints. Use Weight Paint on the body to refine a particular sculpt.

The tool reopens the file and renders both poses from the same front and oblique cameras. In `findings.json`, `neutral_max_distance` measures the greatest distance between corresponding standing and sculpt vertices. It must be within `neutral_tolerance` in Blender units. The copied surface retains the source topology.

Set `joint_radii` wide enough to cover the joint surface. Each region comprises the rest polygons whose centers lie within its radius. The volume check closes that surface patch to the moving joint pivot, then compares its enclosed volume with the same patch at rest. A `volume_tolerance` of 0.20 accepts a volume ratio from 0.80 to 1.20. If any evaluated pose triangle falls to or below `min_face_area_ratio` of its original area, the report lists its polygon index under the affected joint or under `other_collapsed_faces`. A failed tolerance keeps the file, views and report and returns exit code 2.

## Assemble modular parts

From the project folder run `python "$skill/scripts/run_tool.py" model-builder modular-joins kit.blend joins.json output`. Use a new output folder. The source scene supplies the top-level meshes, their materials, lighting and one close-up camera per connection. Frame each seam with visible texture on both sides at the project's render resolution.

Give each part its absolute world position in metres and XYZ Euler rotation in degrees. The existing mesh scale is preserved. For each join, list corresponding evaluated vertex indices in matching order around the connector, including all corners that define its fit. Use the project's tolerance in millimetres.

```json
{
  "tolerance_mm": 0.5,
  "parts": {
    "Straight": {"position_m": [-2, 0, 0], "rotation_deg": [0, 0, 0]},
    "Corner": {"position_m": [0, 0, 0], "rotation_deg": [0, 0, 90]}
  },
  "joins": [{
    "a": {"part": "Straight", "vertices": [1, 2, 5, 6]},
    "b": {"part": "Corner", "vertices": [0, 5, 6, 11]},
    "camera": "Straight joint"
  }]
}
```

Open `output/modell.blend` for the assembly. For each join, `findings.json` identifies the parts, the greatest distance between corresponding corners and the textured PNG. Exit code 2 retains the measurements and views when a join exceeds tolerance. Inspect the images for texture continuity independently of the geometric result.

## Edit railing length and post spacing

Save the project dimensions in meters as `railing.json`. The post section is square. The handrail has the same width and sits on top of the posts.

```json
{"name": "Gallery railing", "length_m": 2.45, "post_spacing_m": 0.6,
 "post_width_m": 0.05, "post_height_m": 0.95, "rail_depth_m": 0.05}
```

Run `python "$skill/scripts/run_tool.py" model-builder railing railing.json output` from the project. Open `output/modell.blend`, select the railing and edit **Length** or **Post Spacing** in its modifier. Length is the outside-to-outside span along X. Posts repeat at the requested center spacing from the first post. The far post always sits flush with the rail end. It replaces any regular post that would overlap it, so the last bay absorbs the remainder.

To check an edit, measure the full handrail and successive post centers on the evaluated mesh. At both ends, the outside post face should line up with the rail end and the top should touch the underside.

## Sweep a handle and repeat trim along its path

Run `python "$skill/scripts/run_tool.py" model-builder profile-sweep part.json output --scene project.blend` from the project folder. Omit `--scene` for a standalone part. Supply the project's XYZ centerline stations in world coordinates and its measured local XY outline in millimeters. List the outline corners counterclockwise, once each. Blender fits a smooth Bézier through the stations.

```json
{
  "name": "Cabinet rail",
  "path_mm": [[17,0,12], [48,3,24], [50,9,80], [17,0,100]],
  "profile_mm": [[-5,-2], [5,-2], [5,1], [2,4], [-5,2]],
  "trim": {"count": 7, "range": [0.15,0.85], "thickness_mm": 3}
}
```

Omit `trim` for a plain sweep. The count includes both ends of the selected arc fraction. The generated collar is 25% wider and deeper than the section. To repeat an existing project mesh instead, replace `"thickness_mm": 3` with `"object": "Ornament"`. Its local origin is the placement point and local Z follows the tangent. Apply the master's scale in the source scene to use its measured dimensions.

Open `output/modell.blend`. Edit the named path to change the bend. Reveal its separate **- Profile** object in the Outliner and edit the outline to change every section. Reopen the saved result and check section width, clearance, both attachments, ridge orientation and spacing as described below, at the project's own stations and against its own surfaces.

Open a working copy of the [editable Blender example](../examples/curved-handle.blend). The brown handle is a three-point 3D Bézier curve named **Handle path**. Its two ends sit at Y = 0 and its middle point at Y = 6 mm. The gold collars are nine instances of **Master collar**.

![A brown vessel with an open handle on the right. Nine gold collars turn with the bend and leave both attachments clear.](../examples/curved-handle.png)

1. **Build the sweep.** Draw the centerline as a 3D Bézier spline. In a separate curve object, draw a closed outline in local XY around the origin. The example section has an 8 mm back edge and an off-center ridge. In a Geometry Nodes modifier on the path, connect the input geometry to **Curve to Mesh → Curve**. Feed the section through **Object Info** (Original space, As Instance off) into **Profile Curve**. Enable **Fill Caps**. This also works for rails and moldings.
2. **Change the bend.** On **Handle path**, turn off **Show trim** in the modifier. In Edit Mode select only the middle control point and move it 10 mm along global X. The two end rings stay in the vessel wall. The measured opening increases from 46.31 to 56.32 mm and the back edge stays 8 mm wide.
3. **Change the section.** In the Outliner show **Section - offset ridge** using its eye icon. Select it, enter Edit Mode, select all points, set the pivot to **Bounding Box Center**, and scale X by 1.5. Every ring now has a 12 mm back edge, and the centerline keeps its bend. Hide the source again. The collar has its own dimensions. If it also needs to widen, scale its master mesh in local X.
4. **Measure the surfaces.** In Object Mode duplicate the handle in place with trim off and use **Object → Convert → Mesh** on the duplicate. With vertex snapping, measure the long back edge of a ring. For clearance, take a horizontal section through the crown at Z = 90 mm and measure parallel to X at Y = 6 mm, from the vessel exterior to the near handle surface. At both attachments inspect each cap corner against the outer and inner walls in section. In the saved example all ten corners end inside the wall, 2.86–2.97 mm beneath the exterior along X. The vessel and handle are separate objects.
5. **Check twist.** Follow the off-center ridge on the mesh from the lower cap, around the crown, to the upper cap. Its raised side faces down at the lower end, outward at the crown and up at the upper end. For an unwanted roll, edit the original path point's **Tilt** (Ctrl+T) and recheck the neighboring rings. Remove the measurement duplicate before continuing.
6. **Repeat an ornament.** Turn **Show trim** back on. The second branch takes the same path through **Trim Curve** (12% to 88%) and **Curve to Points** (Count = 9). Connect **Points** and **Rotation** to **Instance on Points** and use **Master collar** from a second **Object Info** as the instance geometry. The master's local Z follows the tangent. Join the instances to the swept handle. To check center spacing along the bend, divide the trimmed arc length by the number of gaps. In the saved example that is 122.77 mm / 8, or 15.35 mm between adjacent centers. Moving the bend redistributes all nine collars.

## Choose edge controls from the reference

Start with the project's coarse shape and evaluate it with Catmull-Clark active. Match the drawing's section or the photo's view and scale. Locate each visible change in silhouette or surface direction on the actual cage, including where a line fades or stops. A painted line, joint between separate pieces or reflection can resemble a fold. Resolve it from a section, another view or the silhouette where available. Leave uncertain areas editable and record what the source shows.

Choose the treatment per feature, including on an existing model:

- If the evaluated outline and highlight already follow the broad turn, keep the cage there. A nearby sharp detail does not justify tightening the whole mesh.
- If the surface rolls through a measurable band, place a support row on the side that needs a tighter turn. Add a second only where the opposite side also needs control. Take the initial spacing from the visible transition width, then fit the **evaluated** section. The spacing is measured along the cage and is not the final radius.
- For a distinct fold or ridge that reaches a line, weight just its run of existing edges. Follow its ends. Use lower weights on successive segments where the reference softens. Increase the weight only until the section or highlight matches. On a pole or triangle, a short crease can avoid carrying a loop into an unrelated surface.

In a project-specific background Blender script, import the installed `scripts/edge_control.py` helpers. Map the feature to ordered vertices on the project's BMesh. Use the operation selected for that location:

~~~python
from edge_control import set_crease, support_loop

set_crease(bm, fold_vertices, crease_weight)
support_loop(bm, roll_vertices, adjacent_vertices, spacing_in_local_units)
~~~

The second call cuts the quads between two corresponding rows and returns the new vertices. Open strips run to mesh boundaries. Pass `closed=True` for a complete ring, listing its first vertex once. For a feature that dies out inside a surface, lay out a terminating patch or taper the crease along existing edges. On a rigged or shape-keyed mesh, preserve vertex correspondence when selecting a treatment. Work on a separate mesh copy for revisions and keep the subdivision modifier editable.

Re-evaluate from the same view after each correction. Compare the section, silhouette or highlight width at the treated feature **and at an adjacent smooth feature**. Use oblique light to look for dents or an abrupt end to a highlight. Record which reference feature justified each edit and what changed on the evaluated surface. For an unscaled photograph use aligned image distances or proportions.

### Inspect a moving reflection

Choose a patch that includes the suspect surface and a smooth neighbor. Keep both model revisions in the same world-space position. Aim the view approximately along the outward normal of the patch. For example, run this from the project folder:

```powershell
python "$skill/scripts/studio.py" reflection-sweep dented.blend corrected.blend Backrest sweep --target 0 0.047 0.075 --view 0 1 0 --width 0.62
```

Use the mesh name from both files. Set `--target` to the world-space center of the patch, `--view` to the direction from there toward the camera, and `--width` to the desired image width in Blender units. Each scene supplies its frame-1 mesh with the active view layer's viewport modifiers. A separate inspection scene renders a copy in silver under a moving white reflection card. The source files retain their material assignments.

Step through `before/01.png` to `05.png` and their counterparts in `after/`. At each step the camera, material and card position match. Follow the same boundary of the bright stripe through the suspect area and its neighbor. If it misses the patch, adjust the view direction for both revisions.

## Curved panel with a profiled ledge

Trace the project's outer silhouette in local XY. Take at least eight approximately evenly spaced stations going counterclockwise around a smooth, strictly convex outline. Orient a furniture back in this plane before placing it in the scene. Between stations the reference is a periodic interpolating cubic spline. Measure the overall thickness along Z, the height up to the horizontal ledge, and its width normal to the outline between the skirt and raised body walls.

Write the dimensions in millimeters to a project plan, for example:

~~~json
{"name":"Oval cover","outline_mm":[[72,0],[51,34],[0,48],[-51,34],[-72,0],[-51,-34],[0,-48],[51,-34]],
 "height_mm":18,"ledge_height_mm":6,"ledge_width_mm":5,"support_spacing_mm":1,"edge_crease":0.35,"tolerance_mm":0.4}
~~~

Run `python "$skill/scripts/run_tool.py" model-builder profile-ledge plan.json build`. Open `build/modell.blend` to edit the coarse mesh. The Catmull-Clark modifier stays live. Use the reference highlight to choose `support_spacing_mm` (support-loop spacing) and `edge_crease` (edge crease, 0–1). Wider spacing spreads the turn over a larger band. A greater crease concentrates it at the lip and root. Keep spacing below half the ledge width, a quarter of the skirt height and a sixth of the rise above it.

To widen a ledge, change `ledge_width_mm` in a copy of the plan. Run `python "$skill/scripts/run_tool.py" model-builder profile-ledge wider.json wider --scene build/modell.blend`. This moves the original cage loops by the dimensional change and preserves local vertex adjustments. Keep the same object name, outline stations and topology. For direct edits, select a named loop via Vertex Groups in Edit Mode. Inspect the lip and root from a fixed three-quarter view under a broad grazing light. Toggle the modifier and wire overlay to compare cage and surface. Hold the camera and lighting fixed while changing spacing and crease one at a time.

`findings.json` measures the subdivided surface at eight samples per outline interval. It compares the complete top-view silhouette with the reference along its normals. The width ranges from measurements between the skirt at half ledge height and the body one third of the way up the rise. These are wall-to-wall dimensions through the rounds. Exit code 2 retains the measured scene and identifies a missed tolerance. See the [editable instrument casing and matched grazing-light views](../examples/profile-ledge/README.md) for the measured effect of each edge control.

## Build a solid from cross sections

`python "$skill/scripts/run_tool.py" model-builder cross-sections gehaeuse.json work/gehaeuse` creates a mesh, UV layout, Blender file and a report for each stage of construction. Enter ring heights and XY coordinates in meters. Each ring must use the same number of vertices, starting at corresponding points and following a strictly convex contour counterclockwise. Set `xy` on a ring to override its perimeter.

~~~json
{
  "name": "Housing", "bevel": 0.001,
  "parts": [
    {"name": "Body",
     "contour": [[-0.06,-0.04],[0.06,-0.04],[0.06,0.04],[-0.06,0.04]],
     "rings": [{"z":0,"scale":[0.85,0.85]},{"z":0.01},{"z":0.10,"offset":[0.01,0]}]},
    {"name": "Lid groove", "operation": "subtract",
     "contour": [[-0.03,0.01],[0.03,0.01],[0.03,0.014],[-0.03,0.014]],
     "rings": [{"z":0.096},{"z":0.11}]}
  ]
}
~~~

`bevel` sets the bevel. For each part in `parts`, supply its outline (`contour`) and rings (`rings`), with optional scale (`scale`) and offset (`offset`). Additional solids joined with `union` (union) must connect to the existing part. For grooves and openings, a cutter using `subtract` (subtract) must remove material. The check verifies the volume change, one exterior shell, enclosed cavities, consistent closed edges and positive face areas. The final atlas includes bevel faces. A UV transfer modifier keeps the bevel and weighted normals editable. Rebuild the model from the plan whenever edits change its face connectivity. Use separate jobs for separate housing parts.

`--intermediate-views` saves each intermediate build as a Blender file with four orthographic views. Position, viewing directions and image size stay fixed through the final bevel and normals pass. Compare corresponding views to locate the first stage at which a discrepancy appears.

### Automatic face orientation

The model builder corrects inconsistent winding separately on each connected shell. Exterior faces point outward; a nested cavity points into its void. The report records corrected face counts and ambiguous boundaries. Intersecting shells and non-manifold edges need a modeling decision. For open sheets in the atlas bake, set the source object's `front_direction` custom property to a local direction such as `[0, 0, 1]`. An ambiguous front leaves the sheet as modeled. The final shading pass checks corner normals, preserves authored shading and sharp edges, and validates the tangent frame on the UV map used for the normal bake.

## Mount a prop on a hand anchor

`python "$skill/scripts/run_tool.py" model-builder grip quelle.blend griff.json work/montiert` copies the meshes evaluated at the selected frame into a shared grip coordinate system. The output hides the original objects. The mounted prop follows the animated hand anchor.

~~~json
{"name":"Instrument grip","objects":["Messgerät"],"hand_anchor":"Handanker","frame":1,
 "origin":[0.7,0.4,0.36],"forward":[1,0,0],"up":[0,0,1]}
~~~

`objects` lists the prop's scene objects and `hand_anchor` names the anchor. Specify the original prop's origin (`origin`), forward (`forward`) and up (`up`) directions in world coordinates. At the anchor, +Y is forward and +Z is up. Adjust the target frame relative to the anchor with `anchor_forward` (anchor forward), `anchor_up` (anchor up) and `offset`. The third axis completes a right-handed frame. The copied meshes retain their bind-frame shape. For an animated skeleton, bind an unscaled object anchor to the hand bone.

## Add folds to an existing garment mesh

`python "$skill/scripts/run_tool.py" model-builder fold figur.blend stoff.json work/stoff` adds a relative shape key to the named geometry. A value of 0 shows the original shape and 1 applies the full displacement. Use optional vertex-group weights to restrict its influence, for example to pin the waistband.

~~~json
{"object":"Schürze","group":"Stoff","travel_direction":[1,0,0],"displacement_direction":[0,0,1],
 "amplitude_m":0.012,"wavelength_m":0.08,"phase_degrees":0}
~~~

Enter the mesh name in `object` and the vertex group in `group`. Wave travel (`travel_direction`) and displacement (`displacement_direction`) are perpendicular world directions. Amplitude and wavelength (`wavelength_m`) are in meters and phase (`phase_degrees`) in degrees. The source mesh needs enough vertices along the wave. Use the [fit and collision check](passform-engine.md) to measure the new surface against the body and other layers.

## Drape a garment under gravity

Position a single-layer garment around a closed body with outward-facing normals. Save the scene at the desired pose. Use the scene's real-world scale (one Blender unit is one metre in a unitless scene). Paint the pin group at the waist, shoulders or another attachment. Weight 1 holds a vertex in place. Intermediate weights let the cloth yield under gravity. Vertices with zero weight or no group assignment hang freely.

~~~json
{"body":"Dress form","garment":"Skirt","pin_group":"Waist","bending_stiffness":0.1}
~~~

Run `python "$skill/scripts/run_tool.py" model-builder drape cut.blend soft.json result` with a new output folder. The names select objects in the active view layer. Choose a local garment object. Blender simulates its evaluated mesh against the body's current pose. Increasing angular bending stiffness makes the fabric resist folding. The [skirt example](../examples/skirt-drape/README.md) includes the cut, two stiffness settings and both editable results.

Open `result/modell.blend`, select the garment and enter Edit Mode to adjust the settled vertices. In this scene copy, the garment's evaluated shape and modifiers have been baked into the mesh. `findings.json` reports the frame count, residual motion and body penetration. The 0.1 mm drift limit applies to full-weight anchors. With no full-weight anchors, `max_pin_drift_mm` is `null`. Exit code 2 keeps the candidate for inspection when settling, pin drift or penetration misses tolerance.

## Verify a GLB by importing it again

The static export computes normal-map tangents on Blender’s tessellation of each N-gon. For deformable N-gons, it checks the tangent frame on an evaluated copy; the GLB keeps the original morph data and the renderer derives tangents from its UVs. See `tangent_export` in the object’s export report.

When a material uses a different normal-map UV basis or its node graph leaves that basis ambiguous, the whole GLB uses runtime tangents. Each material then uses its exported normal texture coordinates. The export report lists the triggering objects and reasons under `tangent_export`.

~~~powershell
python "$skill/scripts/studio.py" asset quelle.blend work/export --prefix Messgerät --glb --views
python "$skill/scripts/run_tool.py" model-builder reimport quelle.blend work/export/modell.glb work/pruefung --object Messgerät
~~~

Repeat `--object` for every expected mesh. The test imports the GLB into an empty Blender scene and compares the object inventory, world origins, triangle count per material, vertex positions in both directions, triangle winding and per-corner UVs. The positional tolerance (`--tolerance`) defaults to 0.00001 Blender units. The check compares actual corner normals in world space and triangle winding within one degree. The report lists the largest matched corner-normal deviations in both directions under `max_ecknormalen_winkel_grad`. The material check compares directly connected Principled base channels, constants and the image contents of supported color, normal and metallic/roughness maps at 8-bit precision. A mismatched channel or an unresolved node network appears in the findings. Exit code 2 means the comparison completed with discrepancies. This checks static geometry at the current frame. Check animation and appearance in the target renderer separately.

### Check the visible side of a region

Add `--region-views views.json` to the reimport command. Each row names the mesh and a sample on its surface. Give the target and observer in Blender world coordinates after placement, in Blender units. Use points inside faces and repeat samples to cover a larger region.

```json
[
  {"region":"upper panel","object":"Panels","target":[0.2,0.2,0],"observer":[0.2,0.2,2]},
  {"region":"end panel","object":"Panels","target":[2,0.2,0.2],"observer":[4,0.2,0.2]}
]
```

In `findings.json`, each `region_views` row gives the world ray direction from observer to target and the first surface that can block the view (single-sided back faces are skipped until the target). A sample passes when that hit belongs to the requested mesh, lies within `--tolerance` of the target, and presents its geometric front face. Findings are `front`, `back`, `occluded` or `missed`. The check treats mesh geometry as opaque and evaluates winding independently of material shading.

## Source precedence in the model plan

In the [model plan](modellplanung.md), each measurement can have several source values (`source_values_cm`, in centimeters). List all contributing step sources in project-specific order under `source_priority` (source precedence). The first value sets the target. Use the same principle for shape features under the step's `findings`.

~~~json
{"findings":{"Ear outline":{
  "observations":{"Profile photo":"Curved rear edge","Sketch":"Straight rear edge"},
  "source_priority":["Profile photo","Sketch"]}}}
~~~

Record the observations in `observations`. List each source both in the step and in the source register. The JSON retains conflicting original observations and measurements. The modeler decides their order of precedence.

## Finish a custom model

Cross-section and fold commands report topology, orientation, atlas candidates and shading in `findings.json`. In a cross-section plan, `topology` accepts tolerances in meters for dimensions (`dimension_m`), the surface (`surface_m`) and the silhouette (`silhouette_m`). The optional `atlas_size` sets the square texture size in pixels (default 512), and `texel_density` sets the target pixels per meter. A fold plan accepts `test_frames` for deformation checks and `front_side` for a known mesh-local front direction.

For a project-specific background Blender script, put the installed skill's `scripts` directory on its Python import path. After creating the object and its materials, call the shared finishing step before saving the new model. Include the returned measurements in the model report.

~~~python
from model_surface import finish_model

report = finish_model(obj, size=1024)
~~~

The finishing step preserves rig and shape-key topology. For animated assets pass representative frames, for example `frames=[1, 12]`, and regenerate the atlas if an animation changes face connectivity. Existing texture UVs keep their material bindings. The report names the dedicated UV layer for baking.

## Revise the curvature of fitted parts

Read the span direction and the change at midspan from the revised drawing. In a project copy, identify the affected meshes. Mark each fixed connection with a vertex group. Weight 1 fixes a vertex and intermediate weights ease the bend near the joint. On the trim, mark all vertices of its mating faces at weight 1 in a separate group. The base must be a closed mesh with outward normals for signed distance checks.

For example, a drawing that moves the crown of a backrest 8 mm along world Y could specify this revision. Substitute the project names and measurements. Coordinates, displacement and tolerances are physical world millimetres including the scene unit scale. Each connection tolerance limits movement from its original position. An empty part entry lets the whole mesh follow the cage.

```json
{
  "parts": {"Backrest": {"Mounts": 0.1}, "Brass rim": {"Screws": 0.1}},
  "span_axis": "X", "center_shift_mm": [0, 8, 0],
  "control": {"part": "Backrest", "world_mm": [0, 43, 120], "tolerance_mm": 0.25},
  "fits": [{"base": "Backrest", "trim": "Brass rim", "group": "Seat", "gap_mm": 0, "tolerance_mm": 0.15}]
}
```

Supply a separate [model plan](modellplanung.md) with a measured extent from the revised reference. Reserve an independent surface point for `control`. Run from the project folder with a new output directory.

```powershell
python "$skill/scripts/run_tool.py" model-builder assembly original.blend revision.json revised --model-plan dimensions.json
```

Open `revised/modell.blend`. Move the middle lattice plane in Edit Mode for a further change. `findings.json` gives the control point error, signed seat distances at vertices, edge midpoints and triangle centres, and maximum fixed connection drift. `model-plan.json` measures the saved mesh. Exit code 2 retains the evidence for a missed tolerance. Render original and revision from the same project camera and frame with `studio.py render`. Check the visible curve and seam alongside the measurements. Repeat the project gauges on reopened geometry after further edits.

[Practice assembly, revised drawing, plans and fixed-camera comparison](../examples/assembly-lattice/README.md). The seat faces must point toward the base. The report also measures mating area outside the permitted gap band along the seat normals and checks the trim for intrusion into the base.
## Grow a hairstyle from guide strands

Make a mesh patch for the area where hair grows. Parent it to the head object or head bone so it moves as a rigid surface. In a single 3D Curve object, draw open Poly or Bézier splines from root to tip. Place the first point of each spline at a distinct position on the patch. The guides set the resting directions and lengths. Their active material supplies the hair colour.

Save this plan as `hair.json`, substituting your object names and strand count per square centimetre. For a still hairstyle, omit `simulate` or set it to `false`.

For a part, split the scalp mesh along the part into disconnected islands within the same object. The borders can touch, but each side needs its own vertices. Place at least one guide root inside each island and add `"part_by_islands": true` to the plan. Each strand then blends up to three nearby guides on its own island. Omit the option to blend across the whole patch. [Same-camera comparison and measured tip offsets](../examples/guide-hair/README.md#part-the-scalp)

```json
{"scalp": "Scalp", "guides": "Tail guides", "density_per_cm2": 48, "simulate": true}
```

```powershell
python "$skill/scripts/run_tool.py" model-builder hair head.blend hair.json result
```

Open `result/modell.blend`. Each guide supplies one root projected onto the patch. The remaining roots are distributed by surface area. Nearby guides blend their shapes. Static generation uses the current frame. For motion, set the scene's frame range to the head animation, beginning in the resting style. The command bakes damped spring motion into shape keys with increasing influence toward the tips. Playback works without an external cache. This model follows rigid head motion and omits body and strand collisions.

To revise a section, reveal the guide object using its eye icon in the Outliner and edit a guide in the saved scene, save the file and repeat the command with that file as input and a fresh output folder. It replaces the generated hair for that scalp and guide pair. Regenerate after changing the head animation or frame rate. [Editable ponytail and playback measurements](../examples/guide-hair/README.md)
