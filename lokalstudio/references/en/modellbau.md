# Technical models, grip mounting and GLB round-trip checks

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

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

`fase` sets the bevel. For each part in `teile`, supply its outline (`kontur`) and rings (`ringe`), with optional scale (`faktor`) and offset (`versatz`). Additional solids joined with `vereinigen` (union) must connect to the existing part. For grooves and openings, a cutter using `abziehen` (subtract) must remove material. The check verifies the change in volume, a single connected body, consistent closed edges and positive face areas. The result retains editable bevels and weighted normals. Use separate jobs for separate housing parts.

`--zwischenansichten` saves each intermediate build as a Blender file with four orthographic views. Position, viewing directions and image size stay fixed through the final bevel and normals pass. Compare corresponding views to locate the first stage at which a discrepancy appears.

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

## Verify a GLB by importing it again

~~~powershell
python "$skill/scripts/studio.py" asset quelle.blend arbeit/export --prefix Messgerät --glb --views
python "$skill/scripts/modellbau.py" rueckimport quelle.blend arbeit/export/modell.glb arbeit/pruefung --objekt Messgerät
~~~

Repeat `--objekt` for every expected mesh. The test imports the GLB into an empty Blender scene and compares the object inventory, world origins, triangle count per material, vertex positions in both directions, triangle winding and per-corner UVs. The positional tolerance (`--toleranz`) defaults to 0.00001 Blender units. Face normals have a tolerance of about one degree. The material check compares directly connected Principled base channels, constants and the image contents of supported color, normal and metallic/roughness maps at 8-bit precision. A mismatched channel or an unresolved node network appears in the findings. Exit code 2 means the comparison completed with discrepancies. This checks static geometry at the current frame. Check animation and appearance in the target renderer separately.

## Source precedence in the model plan

In the [model plan](modellplanung.md), each measurement can have several source values (`belege_cm`, in centimeters). List all contributing step sources in project-specific order under `quellenvorrang` (source precedence). The first value sets the target. Use the same principle for shape features under the step's `befunde` (findings).

~~~json
{"befunde":{"Ear outline":{
  "aussagen":{"Profile photo":"Curved rear edge","Sketch":"Straight rear edge"},
  "quellenvorrang":["Profile photo","Sketch"]}}}
~~~

Record the observations in `aussagen`. List each source both in the step and in the source register. The JSON retains conflicting original observations and measurements. The modeler decides their order of precedence.
