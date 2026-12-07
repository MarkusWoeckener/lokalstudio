# Build a two-handled storage jar in Blender

Use a dimensioned drawing to make an editable Blender asset with a hollow interior and two handles you can see through. This example follows an illustrated reconstruction of an Egyptian Middle Kingdom storage or transport jar. The dimensions belong to this design.

![Reference sheet showing the jar from the front, side and top, with a cross-section and dimensions: 31 cm tall, 23 cm across the belly, 12 cm at the mouth and 9 cm across the foot.](reference.png)

## Build from your drawing on the command line

Start PowerShell in a fresh project folder. Set `$skill` to the installed Lokalstudio directory and `$blender` to your Blender executable. Copy the [example plan](jar.json) into the project:

~~~powershell
Copy-Item -LiteralPath "$skill/references/en/storage-jar/jar.json" -Destination jar.json -ErrorAction Stop
~~~

Place your drawing beside the plan. Set `reference` to its filename. For the pictured example, use this copy instead:

~~~powershell
Copy-Item -LiteralPath "$skill/references/en/storage-jar/reference.png" -Destination drawing.png -ErrorAction Stop
~~~

Edit `jar.json` before building. The program revolves the section you enter and packs the drawing into the editable Blender file.

1. On a front elevation, locate the centerline and foot baseline. Calibrate centimeters per pixel from a dimension on the same view. At each change in curvature, record the height above the baseline and twice the horizontal distance from the centerline to the body outline. Exclude the handles. Use the dimension labels for known widths. Put the resulting **[height, outside diameter]** pairs in `outer_profile_cm`, from the foot at zero to the top lip. Add intermediate pairs where the silhouette curves.
2. Read `wall_cm` (radial wall thickness) and `base_cm` from the section or record your assumptions. For each bend of the right handle centerline, enter **[distance from centerline, height above baseline]** in `handle_path_cm`. Place both ends inside the body wall and set the tube radius in `handle_radius_cm`. Where the tube is thicker than the wall, let each end run into the wall along its surface normal, so the end stays between the outside and the inside. The generator mirrors this path for the left handle. The body mesh and two editable handle curves remain separate parts of the asset collection.
3. Enter the project finish in `material` and its linear RGB color in `linear_rgb`. The template gives a matte red clay approximation. The dimensions of 31 × 23 cm, the 12 cm outside lip, 9 cm foot and clay color all belong to the example. Use your drawing's values and surface evidence for a different jar.

Run the build into a new output folder:

~~~powershell
& $blender --background --factory-startup --disable-autoexec --threads 3 --python-exit-code 1 --python "$skill/scripts/storage_jar.py" -- jar.json result
if ($LASTEXITCODE -ne 0) { throw "Jar build failed." }
Get-Content -LiteralPath result/measurements.json -Raw
~~~

Open `result/preview.png` to inspect the silhouette and handle openings. The builder reopens `result/jar.blend`, measures the saved body mesh at each specified height and checks all diameters and overall height within 0.001 cm. Compare the report's foot, belly and outside lip with the dimensions on the drawing. A passing dimension check leaves the traced shape between those levels and the material appearance for visual inspection. Change the project plan and choose another output folder for a revision.

## Use a local agent

Give an agent access to the project files and local terminal. Supply the installed skill's `SKILL.md` path if it cannot discover Lokalstudio. For example:

> Use the Lokalstudio storage-jar tutorial with drawing.png in this project. Trace the section and handles from this drawing, use its marked dimensions and identify any assumptions. Use the material specified in my project notes. Give me the editable Blender file, a preview and the measured dimensions from the reopened file.

In this example, the agent found a matte, reddish-brown vessel clay called `gefaesston` in the library. It used that clay for the jar and embedded its textures in the Blender file.

## Decide what the drawing means for your jar

One label on the sheet reads “12 cm” at the mouth. That could describe the full width across the lip or the space a lid or stopper would have to fit into. The worked example uses 12 cm across the **outside** of the lip. If the opening matters for your project, say what you mean in the same chat. For example:

> I want to fit a stopper into this jar. Make the clear opening 12 cm across. Keep the jar 31 cm tall and the belly 23 cm wide.

That request would produce a different jar from the one pictured here. If the pictured proportions suit your project, you can go straight to reviewing the result.

## Review the result in the chat

The `.blend` file is the asset you can edit or reuse. The PNG lets you judge the shape before opening Blender. Here are the three previews from the original session, in order.

**First preview.** Look at the silhouette against the light background. You can already see the narrow foot, the rounded lip and the two handle openings.

![First render: a pale clay jar with angular shoulder handles and a lightly mottled surface against a grey background.](first-render.png)

**Second preview.** The warmer lighting and dark background make the horizontal wheel marks easy to see. This is a useful point to give feedback in everyday language, for example, “I like the clay colour. Could you make the rings around the belly more subtle?”

![Second render: a reddish-brown jar with smaller handle loops and pronounced horizontal ridges around the belly.](revised-render.png)

**Finished jar.** Compare the lower belly with the second preview. The sides are fuller and the wheel marks are finer. The upper bends of the handles were also smoothed. Checks on the saved model found no overlapping faces in either handle region.

![Final render: the jar has a fuller lower body, fine horizontal wheel marks and two rounded, open shoulder handles.](finished-jar.png)

If you need a measurement or prefer a written description, ask directly:

> How wide is the rim on the saved jar, and how much space is there inside it? Give me both measurements in centimetres.

For the pictured jar, the answer is **11.99 cm across the outside** and **8.85 cm clear inside**. Those numbers let you decide whether a stopper will fit, something the preview alone cannot tell you.

You can ask for a revision in the same chat. Name the part, describe what you want to change, and mention anything you already like. For example, if the handles look too heavy for your version:

> Make both handles a little slimmer. I like the belly shape and the matte clay, so keep those. Show me the jar from the same angle so I can compare.
