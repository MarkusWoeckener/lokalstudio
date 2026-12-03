# Technical models, grip mounting and GLB round-trip checks

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Sweep a handle and repeat trim along its path

Run `python "$skill/scripts/modellbau.py" profilpfad part.json output --szene project.blend` from the project folder. Omit `--szene` for a standalone part. Supply the project's XYZ centerline stations in world coordinates and its measured local XY outline in millimeters. List the outline corners counterclockwise, once each. Blender fits a smooth Bézier through the stations.

```json
{
  "name": "Cabinet rail",
  "pfad_mm": [[17,0,12], [48,3,24], [50,9,80], [17,0,100]],
  "profil_mm": [[-5,-2], [5,-2], [5,1], [2,4], [-5,2]],
  "zier": {"anzahl": 7, "bereich": [0.15,0.85], "dicke_mm": 3}
}
```

Omit `zier` for a plain sweep. The count includes both ends of the selected arc fraction. The generated collar is 25% wider and deeper than the section. To repeat an existing project mesh instead, replace `"dicke_mm": 3` with `"objekt": "Ornament"`. Its local origin is the placement point and local Z follows the tangent. Apply the master's scale in the source scene to use its measured dimensions.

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

## Curved panel with a profiled ledge

Trace the project's outer silhouette in local XY. Take at least eight approximately evenly spaced stations going counterclockwise around a smooth, strictly convex outline. Orient a furniture back in this plane before placing it in the scene. Between stations the reference is a periodic interpolating cubic spline. Measure the overall thickness along Z, the height up to the horizontal ledge, and its width normal to the outline between the skirt and raised body walls.

Write the dimensions in millimeters to a project plan, for example:

~~~json
{"name":"Oval cover","kontur_mm":[[72,0],[51,34],[0,48],[-51,34],[-72,0],[-51,-34],[0,-48],[51,-34]],
 "hoehe_mm":18,"absatzhoehe_mm":6,"absatzbreite_mm":5,"stuetzabstand_mm":1,"kantenfalte":0.35,"toleranz_mm":0.4}
~~~

Run `python "$skill/scripts/modellbau.py" profilkante plan.json build`. Open `build/modell.blend` to edit the coarse mesh. The Catmull-Clark modifier stays live. Use the reference highlight to choose `stuetzabstand_mm` (support-loop spacing) and `kantenfalte` (edge crease, 0–1). Wider spacing spreads the turn over a larger band. A greater crease concentrates it at the lip and root. Keep spacing below half the ledge width, a quarter of the skirt height and a sixth of the rise above it.

To widen a ledge, change `absatzbreite_mm` in a copy of the plan. Run `python "$skill/scripts/modellbau.py" profilkante wider.json wider --szene build/modell.blend`. This moves the original cage loops by the dimensional change and preserves local vertex adjustments. Keep the same object name, outline stations and topology. For direct edits, select a named loop via Vertex Groups in Edit Mode. Inspect the lip and root from a fixed three-quarter view under a broad grazing light. Toggle the modifier and wire overlay to compare cage and surface. Hold the camera and lighting fixed while changing spacing and crease one at a time.

`befund.json` measures the subdivided surface at eight samples per outline interval. It compares the complete top-view silhouette with the reference along its normals. The width ranges from measurements between the skirt at half ledge height and the body one third of the way up the rise. These are wall-to-wall dimensions through the rounds. Exit code 2 retains the measured scene and identifies a missed tolerance. See the [editable instrument casing and matched grazing-light views](../examples/profile-ledge/README.md) for the measured effect of each edge control.

## Build a solid from cross sections

`python "$skill/scripts/modellbau.py" querschnitte gehaeuse.json arbeit/gehaeuse` creates a mesh, UV layout, Blender file and a report for each stage of construction. Enter ring heights and XY coordinates in meters. Each ring must use the same number of vertices, starting at corresponding points and following a strictly convex contour counterclockwise. Set `xy` on a ring to override its perimeter.

~~~json
{
  "name": "Housing", "fase": 0.001,
  "teile": [
    {"name": "Body",
     "kontur": [[-0.06,-0.04],[0.06,-0.04],[0.06,0.04],[-0.06,0.04]],
     "ringe": [{"z":0,"faktor":[0.85,0.85]},{"z":0.01},{"z":0.10,"versatz":[0.01,0]}]},
    {"name": "Lid groove", "operation": "abziehen",
     "kontur": [[-0.03,0.01],[0.03,0.01],[0.03,0.014],[-0.03,0.014]],
     "ringe": [{"z":0.096},{"z":0.11}]}
  ]
}
~~~

`fase` sets the bevel. For each part in `teile`, supply its outline (`kontur`) and rings (`ringe`), with optional scale (`faktor`) and offset (`versatz`). Additional solids joined with `vereinigen` (union) must connect to the existing part. For grooves and openings, a cutter using `abziehen` (subtract) must remove material. The check verifies the volume change, one exterior shell, enclosed cavities, consistent closed edges and positive face areas. The final atlas includes bevel faces. A UV transfer modifier keeps the bevel and weighted normals editable. Rebuild the model from the plan whenever edits change its face connectivity. Use separate jobs for separate housing parts.

`--zwischenansichten` saves each intermediate build as a Blender file with four orthographic views. Position, viewing directions and image size stay fixed through the final bevel and normals pass. Compare corresponding views to locate the first stage at which a discrepancy appears.

### Automatic face orientation

The model builder corrects inconsistent winding separately on each connected shell. Exterior faces point outward; a nested cavity points into its void. The report records corrected face counts and ambiguous boundaries. Intersecting shells and non-manifold edges need a modeling decision. For open sheets in the atlas bake, set the source object's `front_direction` custom property to a local direction such as `[0, 0, 1]`. An ambiguous front leaves the sheet as modeled. The final shading pass checks corner normals, preserves authored shading and sharp edges, and validates the tangent frame on the UV map used for the normal bake.

## Mount a prop on a hand anchor

`python "$skill/scripts/modellbau.py" griff quelle.blend griff.json arbeit/montiert` copies the meshes evaluated at the selected frame into a shared grip coordinate system. The output hides the original objects. The mounted prop follows the animated hand anchor.

~~~json
{"name":"Instrument grip","objekte":["Messgerät"],"handanker":"Handanker","frame":1,
 "ursprung":[0.7,0.4,0.36],"vorne":[1,0,0],"oben":[0,0,1]}
~~~

`objekte` lists the prop's scene objects and `handanker` names the anchor. Specify the original prop's origin (`ursprung`), forward (`vorne`) and up (`oben`) directions in world coordinates. At the anchor, +Y is forward and +Z is up. Adjust the target frame relative to the anchor with `ankervorne` (anchor forward), `ankeroben` (anchor up) and `versatz` (offset). The third axis completes a right-handed frame. The copied meshes retain their bind-frame shape. For an animated skeleton, bind an unscaled object anchor to the hand bone.

## Add folds to an existing garment mesh

`python "$skill/scripts/modellbau.py" falten figur.blend stoff.json arbeit/stoff` adds a relative shape key to the named geometry. A value of 0 shows the original shape and 1 applies the full displacement. Use optional vertex-group weights to restrict its influence, for example to pin the waistband.

~~~json
{"objekt":"Schürze","gruppe":"Stoff","verlauf":[1,0,0],"hub":[0,0,1],
 "amplitude_m":0.012,"wellenlaenge_m":0.08,"phase_grad":0}
~~~

Enter the mesh name in `objekt` and the vertex group in `gruppe`. Wave travel (`verlauf`) and displacement (`hub`) are perpendicular world directions. Amplitude and wavelength (`wellenlaenge_m`) are in meters and phase (`phase_grad`) in degrees. The source mesh needs enough vertices along the wave. Use the [fit and collision check](passform-engine.md) to measure the new surface against the body and other layers.

## Drape a garment under gravity

Position a single-layer garment around a closed body with outward-facing normals. Save the scene at the desired pose. Use the scene's real-world scale (one Blender unit is one metre in a unitless scene). Pin the waist, shoulders or another attachment in a vertex group. Every positive group weight fixes that vertex completely. Leave the rest of the cloth free.

~~~json
{"body":"Dress form","garment":"Skirt","pin_group":"Waist","bending_stiffness":0.1}
~~~

Run `python "$skill/scripts/modellbau.py" drape cut.blend soft.json result` with a new output folder. The names select objects in the active view layer. Choose a local garment object. Blender simulates its evaluated mesh against the body's current pose. Increasing angular bending stiffness makes the fabric resist folding. The [skirt example](../examples/skirt-drape/README.md) includes the cut, two stiffness settings and both editable results.

Open `result/modell.blend`, select the garment and enter Edit Mode to adjust the settled vertices. In this scene copy, the garment's evaluated shape and modifiers have been baked into the mesh. `befund.json` reports the frame count, residual motion, maximum pin drift and body penetration. Exit code 2 keeps the candidate for inspection when settling, pin drift or penetration misses tolerance.

## Verify a GLB by importing it again

The static export computes normal-map tangents on Blender’s tessellation of each N-gon. For deformable N-gons, it checks the tangent frame on an evaluated copy; the GLB keeps the original morph data and the renderer derives tangents from its UVs. See `tangent_export` in the object’s export report.

When a material uses a different normal-map UV basis or its node graph leaves that basis ambiguous, the whole GLB uses runtime tangents. Each material then uses its exported normal texture coordinates. The export report lists the triggering objects and reasons under `tangent_export`.

~~~powershell
python "$skill/scripts/studio.py" asset quelle.blend arbeit/export --prefix Messgerät --glb --views
python "$skill/scripts/modellbau.py" rueckimport quelle.blend arbeit/export/modell.glb arbeit/pruefung --objekt Messgerät
~~~

Repeat `--objekt` for every expected mesh. The test imports the GLB into an empty Blender scene and compares the object inventory, world origins, triangle count per material, vertex positions in both directions, triangle winding and per-corner UVs. The positional tolerance (`--toleranz`) defaults to 0.00001 Blender units. The check compares actual corner normals in world space and triangle winding within one degree. The report lists the largest matched corner-normal deviations in both directions under `max_ecknormalen_winkel_grad`. The material check compares directly connected Principled base channels, constants and the image contents of supported color, normal and metallic/roughness maps at 8-bit precision. A mismatched channel or an unresolved node network appears in the findings. Exit code 2 means the comparison completed with discrepancies. This checks static geometry at the current frame. Check animation and appearance in the target renderer separately.

## Source precedence in the model plan

In the [model plan](modellplanung.md), each measurement can have several source values (`belege_cm`, in centimeters). List all contributing step sources in project-specific order under `quellenvorrang` (source precedence). The first value sets the target. Use the same principle for shape features under the step's `befunde` (findings).

~~~json
{"befunde":{"Ear outline":{
  "aussagen":{"Profile photo":"Curved rear edge","Sketch":"Straight rear edge"},
  "quellenvorrang":["Profile photo","Sketch"]}}}
~~~

Record the observations in `aussagen`. List each source both in the step and in the source register. The JSON retains conflicting original observations and measurements. The modeler decides their order of precedence.

## Finish a custom model

Cross-section and fold commands report topology, orientation, atlas candidates and shading in `befund.json`. In a cross-section plan, `topologie` accepts tolerances in meters for dimensions (`mass_m`), the surface (`oberflaeche_m`) and the silhouette (`silhouette_m`). The optional `atlasgroesse` sets the square texture size in pixels (default 512), and `texeldichte` sets the target pixels per meter. A fold plan accepts `pruefframes` for deformation checks and `vorderseite` for a known mesh-local front direction.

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
python "$skill/scripts/modellbau.py" baugruppe original.blend revision.json revised --modellplan dimensions.json
```

Open `revised/modell.blend`. Move the middle lattice plane in Edit Mode for a further change. `befund.json` gives the control point error, signed seat distances at vertices, edge midpoints and triangle centres, and maximum fixed connection drift. `modellplan.json` measures the saved mesh. Exit code 2 retains the evidence for a missed tolerance. Render original and revision from the same project camera and frame with `studio.py render`. Check the visible curve and seam alongside the measurements. Repeat the project gauges on reopened geometry after further edits.

[Practice assembly, revised drawing, plans and fixed-camera comparison](../examples/assembly-lattice/README.md). The seat faces must point toward the base. The report also measures mating area outside the permitted gap band along the seat normals and checks the trim for intrusion into the base.
## Grow a hairstyle from guide strands

Make a mesh patch for the area where hair grows. Parent it to the head object or head bone so it moves as a rigid surface. In a single 3D Curve object, draw open Poly or Bézier splines from root to tip. Place the first point of each spline at a distinct position on the patch. The guides set the resting directions and lengths. Their active material supplies the hair colour.

Save this plan as `hair.json`, substituting your object names and strand count per square centimetre. For a still hairstyle, omit `simulate` or set it to `false`.

```json
{"scalp": "Scalp", "guides": "Tail guides", "density_per_cm2": 48, "simulate": true}
```

```powershell
python "$skill/scripts/modellbau.py" frisur head.blend hair.json result
```

Open `result/modell.blend`. Each guide supplies one root projected onto the patch. The remaining roots are distributed by surface area. Nearby guides blend their shapes. Static generation uses the current frame. For motion, set the scene's frame range to the head animation, beginning in the resting style. The command bakes damped spring motion into shape keys with increasing influence toward the tips. Playback works without an external cache. This model follows rigid head motion and omits body and strand collisions.

To revise a section, reveal the guide object using its eye icon in the Outliner and edit a guide in the saved scene, save the file and repeat the command with that file as input and a fresh output folder. It replaces the generated hair for that scalp and guide pair. Regenerate after changing the head animation or frame rate. [Editable ponytail and playback measurements](../examples/guide-hair/README.md)
