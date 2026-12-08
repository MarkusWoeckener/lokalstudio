# A generated portrait that can blink and open its mouth

![Neutral, closed eyes and open mouth, each from the original front, profile and oblique cameras.](comparison.jpg)

## Installed-skill run

> make this face able to blink and open its mouth

A fresh English-language session started with a 31.5 cm, open-eyed portrait built by the #43 face workflow and the project skill installed from the release ZIP. The session received the project location and the request above. It found the expression workflow in the installed skill, ran `shape-study face-poses` on `face.blend`, and delivered `portrait-expressions/portrait.blend`, the comparison sheet, nine individual renders and the [pose measurements](poses.json). Blender 5.3 reopened the saved neutral file to evaluate and render each expression. A second background run verified the saved camera transforms and orthographic scales against the input. All nine RGBA images matched the independently reviewed renders pixel for pixel.

| SHA-256 record | Digest |
| --- | --- |
| Input portrait | `a99f9f45d97630c94da51c47ce642f15d377a7dd0b1ceaa8b5beef6752b49b99` |
| Release ZIP, built at `f954720` and verified by its installer | `f49802c91c104a1a77a1ec5a694268deaac5c1dc7851b920f281ec38cb75a291` |
| Delivered portrait | `507ca4886fe6d88d108eabd95bb568a7dd3ba822bf3e89c4b74bb3ea8726fb78` |
| Comparison sheet | `737c0f3adf2ca1b658e4b6506b05ece1ba5d833b60941d6566784c405e4f4f44` |

## Geometry after reopening

The original Multires level 2 contributes 61,184 triangles. Separating the eye surfaces at the lid edges adds 152 coincident margin vertices in neutral. All triangles map back to their original vertices in order. The exterior eye loops each have 76 vertices. The lip loop has 96.

- **Blink.** The largest measured lid separation across both eyes was below 0.000011 mm. The check included the corner turns. The lids met without penetration, and no new skin foldbacks appeared. The smallest measured skin triangle retained 34.3% of its neutral area.
- **Mouth.** The center lip gap increased from 2.65 to 15.00 mm. The input had 52 intersecting face pairs near one mouth corner. They persisted during the isolated blink and all resolved in the open pose. The smallest measured skin triangle in the open mouth retained 30.4% of its neutral area.
- **Projection.** All 61 witnesses on the two lips and four lid patches stayed within 0.000019 mm of their intended posed sculpt points. The maximum difference from the expected deformed Multires surface was below 0.000009 mm in each pose.
- **Distance to the sculpt.** The mean target-vertex distance to the posed project sculpt was 0.10839 mm in neutral, 0.11226 mm with closed eyes and 0.11118 mm with the mouth open. The largest distance was 16.80 mm in all three poses. It was present in the input at the bottom cut of the bust.

The [reopen regression](../../blender_portrait_poses.py) checks the fractional controls together, including 25%, 50%, 75% and 95%, and rejects an inactive blink and a true triangle crossing. Two independent reviews rechecked the originally failing locations. The mouth-corner angle changed from 4.92° to 4.86° when opened. The affected exterior eyelid triangle retained 89% of its area.

The generated mesh and images adapt Lee Perry-Smith's *Infinite, 3D Head Scan*, converted by Morgan McGuire and Guedis Cardenas and prepared by Keijiro Takahashi. The model was fitted to project references and rigged for these expressions. The project Blender files contain the packed portrait references and are retained locally. [Source and CC BY 3.0 credits](../../../lokalstudio/references/examples/face-study/License.txt)
