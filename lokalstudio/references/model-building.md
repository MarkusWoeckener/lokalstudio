# Build technical models from plans

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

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

Open a working copy of the [editable Blender example](examples/curved-handle.blend). The brown handle is a three-point 3D Bézier curve named **Handle path**. Its two ends sit at Y = 0 and its middle point at Y = 6 mm. The gold collars are nine instances of **Master collar**.

![A brown vessel with an open handle on the right. Nine gold collars turn with the bend and leave both attachments clear.](examples/curved-handle.png)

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

`findings.json` measures the subdivided surface at eight samples per outline interval. It compares the complete top-view silhouette with the reference along its normals. The width ranges from measurements between the skirt at half ledge height and the body one third of the way up the rise. These are wall-to-wall dimensions through the rounds. Exit code 2 retains the measured scene and identifies a missed tolerance. See the [editable instrument casing and matched grazing-light views](examples/profile-ledge/README.md) for the measured effect of each edge control.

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

## Source precedence in the model plan

In the [model plan](model-planning.md), each measurement can have several source values (`source_values_cm`, in centimeters). List all contributing step sources in project-specific order under `source_priority` (source precedence). The first value sets the target. Use the same principle for shape features under the step's `findings`.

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

Supply a separate [model plan](model-planning.md) with a measured extent from the revised reference. Reserve an independent surface point for `control`. Run from the project folder with a new output directory.

```powershell
python "$skill/scripts/run_tool.py" model-builder assembly original.blend revision.json revised --model-plan dimensions.json
```

Open `revised/modell.blend`. Move the middle lattice plane in Edit Mode for a further change. `findings.json` gives the control point error, signed seat distances at vertices, edge midpoints and triangle centres, and maximum fixed connection drift. `model-plan.json` measures the saved mesh. Exit code 2 retains the evidence for a missed tolerance. Render original and revision from the same project camera and frame with `studio.py render`. Check the visible curve and seam alongside the measurements. Repeat the project gauges on reopened geometry after further edits.

[Practice assembly, revised drawing, plans and fixed-camera comparison](examples/assembly-lattice/README.md). The seat faces must point toward the base. The report also measures mating area outside the permitted gap band along the seat normals and checks the trim for intrusion into the base.
## Build a fractured shell and a linked spur gear train

~~~powershell
python "$skill/scripts/run_tool.py" scene-tools mechanism "$skill/templates/atelier/mechanik.json" work/mechanik
~~~

Under `shell`, set `opening_degrees` (opening angle in degrees), `radius_m` (radius) and `wall_m` (wall thickness in meters). The plan also controls sampling. The open edges have modeled wall faces. Under `gear_train` (gear train), list the tooth counts in `teeth`. Module (`module_m`), face width (`width_m`) and bore radius (`bore_radius_m`) are in meters. The generator calculates tooth flanks with a 20° pressure angle, center distances and opposing rotation ratios. The first gear drives the others through Blender drivers. Use the model for 3D design and motion checks.

## Build and inspect a parametric arch

`scripts/build_arch.py` defines a parametric voussoir (wedge-shaped arch stone) using inner radius, outer radius and angular interval. For your own object, record the dimensions and reference points on the model. Add small bevels once the silhouette and mating faces are correct.

```powershell
python "$skill/scripts/studio.py" asset work/bogen.blend work/modellpruefung --prefix Wedge --prefix Pillar --views --glb
```

The command processes mesh objects in the current scene whose names match the given prefixes (`Wedge` for arch stones and `Pillar` for piers in the example). Scenes built before the English names still match, because the tool also tries the legacy German spellings such as `Keil` and `Pfeiler`, at the saved frame. Omit the prefixes to include all mesh objects. `modell.json` records world-space bounds after modifiers, triangle count, UV layers, materials, open edges and zero-area polygons. Dimensions are in Blender units. `scale_length` records the configured scale factor. Investigate open edges on solid parts. An intentionally open surface may correctly have them.

`--views` writes four orthographic inspection images under neutral lighting. `--glb` writes the selected mesh objects to `modell.glb`. The helper is intended for static meshes. Before engine export, map procedural Blender shading to exportable material channels and textures where needed. For acceptance, inspect the imported model in the target engine for scale, orientation and visible material differences.
