# Building materials, painted finishes and inlays

The native Blender materials use local object coordinates in meters. Apply the object scale before assigning a material. These materials also work without UVs. The portable maps use UVs, sRGB color, linear ORM data (occlusion, roughness, metallic) and OpenGL normals (+Y). The width below represents one square repeat of the color map. These dimensions are design estimates.

- **Rose granite** (`rose_granite`), 24 cm. Use for the KV62 sarcophagus lid and granite components in the Sahure temple. The mineral structure derives from ambientCG’s CC0 Granite006B scan. Processing distinguishes the appearance of quartz and feldspar.
- **Quartzite** (`quartzite`), 18 cm. Use for the sarcophagus box. The base color comes from the project’s quartzite sample, with individual crystals and varying polish.
- **Wall plaster** (`wall_plaster`), 42 cm. Unpainted plaster based on Poly Haven’s CC0 White Plaster Rough 02 scan, with a warm neutral base color.
- **Sandstone** (`sandstone`), 66 cm. Based on Poly Haven’s CC0 Sandstone Cracks. The KV62 prototype uses this as an approximation of the floor. Identifying the actual floor stone requires separate evidence.
- **Pigment layer** (`pigment_layer`), 25 cm. Matte mineral paint with variable coverage. Adjust the two color stops in the **Pigmentton** (pigment hue) node to match the evidence. The starting color is ochre. For a motif, connect the color and coverage mask derived from the object reference.
- **Gesso** (`gesso`), 11.5 cm. A fine, pale ground such as that beneath gilded KV62 objects. On objects with surviving gilding, expose it only where losses are documented.
- **Obsidian** (`obsidian`), 34 cm. Dark polished inlay, including the jackal’s eyes and dark knobs. The native material uses a directional three-dimensional color pattern for the smoky glass body.
- **Rock crystal** (`rock_crystal`), 7 cm. A clear, closed inlay. The native version contains localized internal veils. The portable version uses transmission and surface roughness. Place a contrasting pattern behind the object to inspect refraction.

## Project sources

Fine localized fluid inclusions along healed fractures served as the visual reference for rock crystal. The volume shader abstracts this structure. [GIA, Inclusions in Gemstones, figures 7 and 9](https://www.gia.edu/gems-gemology/summer-2022-colored-stones-unearthed)

These surfaces are reusable. Color, wear and inclusions are approximations. Reconstruct specific inscriptions and damaged areas from sources for each object.
