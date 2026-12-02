# Build a two-handled storage jar in Blender

Use a dimensioned drawing to make an editable Blender asset with a hollow interior and two handles you can see through. This example follows an illustrated reconstruction of an Egyptian Middle Kingdom storage or transport jar. The dimensions belong to this design.

![Reference sheet showing the jar from the front, side and top, with a cross-section and dimensions: 31 cm tall, 23 cm across the belly, 12 cm at the mouth and 9 cm across the foot.](reference.png)

## Try it with Lokalstudio

You need Blender, the installed Lokalstudio skill and a local agent that can run Blender in the background. Open a chat in the project folder where you want the asset, attach the [reference sheet](reference.png), and ask:

> Use $lokalstudio to turn the jar on this sheet into an editable Blender asset. Use a matching clay from the material library. If there isn't one, create it and add it to the library. Give me the Blender file and a preview.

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
