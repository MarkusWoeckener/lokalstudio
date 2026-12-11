# KV62 surfaces for excavated objects

Each material includes three tileable 1536 × 1536 pixel images. Color uses sRGB. ORM stores ambient occlusion in red, roughness in green and metallic in blue. The normal map uses positive Y in tangent space (OpenGL). In Blender, choose **File → Append → Material** and load the single marked material in the relevant file. All three images are packed. Unwrap the mesh and scale the UVs to the tile width below. The longitudinal grain of wood and ivory runs along V.

Colors are modeling assumptions under white light. No colorimetric measurements were taken from the historical objects for these samples. Each sample represents a continuous patch of material. Add condition, inlays, leaf joints, losses, decoration, substrate and lettering from sources for the specific object.

## Uses and evidence

- **Gold leaf** (`gold_leaf`, 100 mm). Gilded surfaces on guardian statues 22/29 and couch 35. Fine, locally interrupted wrinkles, a gently uneven substrate and variable polish. The leaf size is unknown, and the repeating tile contains no leaf edge. Throne 91 has separately documented beaten gold sheet. Carter card 22/2.
- **Black resin coating** (`black_resin`, 100 mm). Dark coating with soft reflections on guardian figures and couch bases. The layer follows the carving. Evidence for wood grain and cracks does not extend over the entire surface.
- **Blue-green faience** (`faience`, 80 mm). Based on the color of vase 25 and small antechamber finds. A slightly varied glaze over fine grain with occasional shallow depressions. The dark blue fields on footstool 90 require a separate color.
- **Ivory** (`ivory`, 80 mm). Polished longitudinal section for inlay on ebony chair 39 and pale furniture details. The red tongues of the composite creatures on couch 137 require their own finish. A tusk cut across the grain shows a different pattern. Carter card 39/1 and a photograph of the ivory casket at the Grand Egyptian Museum.
- **Ebony** (`ebony`, 100 mm). Dark brown-black longitudinal grain with dense fibers and small, elongated vessel openings. Use on chair 39, bed 47 and the ebony parts of box 56. Align grain with the length of each strip. Carter card 39/1.
- **Natural-colored rush weave** (`rush_weave`, 80 mm). A simple over-under weave at 4 mm pitch. Pitch and natural color are modeling assumptions. Stool 84 has a documented rush seat. The project uses a white finish and actual woven geometry to show the openings. On a closed surface the map conveys relief alone. For stool 84, retain the white finish and the geometry at visible edges and silhouettes. Loose papyrus stalks 36a and the gilded imitation weave of couch 35 have their own forms. Carter cards 84 and 36a.
- **Leather** (`rawhide`, 80 mm). Fine follicle pores, irregular patches of grain and changes in the direction of matte reflections for chariot straps and bindings such as those on 120/121. The undyed brown color, species and processing state are approximate. The find cards identify leather but leave tanning unresolved. The black, brittle leather residue on shrine 108 needs a separate representation of its condition. Carter cards 120/2, 121/3 and 108/07.
- **Silver** (`silver`, 70 mm). Metallic surface with slight localized tarnish. Silver is documented on the claws of bed 47 and jackal 261. The jackal’s explicitly dark corroded claws need heavier corrosion. The attribution for the sledge of shrine 108 remains disputed. Carter card 47/2.
- **Copper** (`copper`, 70 mm). Warm metal with slight variations in oxidation and fine tool marks. Carter identifies copper shoes on chest 32 and copper clamps, hooks and angle pieces on couch 137. Avoid uniform artificial green patina. Use separate materials for bronze and gilded bronze. Carter cards 32/2 and 137/3.

## Existing materials used as references

The gold leaf and resin incorporate median color and roughness values from the registered Anubis maps. Both source images measure 2048 × 1316 pixels and have layouts specific to the object. The new patterns are independently tileable. Guardian-figure and small-find materials provide additional color references. Object assignments follow the cited Carter cards.

## Sample plates

The [reviewed material samples](../../lokalstudio/references/material-samples.html) show a 60 mm sphere in soft and raking light and a 28 mm surface detail. The distinction between polished metal and tarnish follows the [Canadian Conservation Institute](https://www.canada.ca/en/conservation-institute/services/care-objects/metals/basic-care-recognizing-metals-corrosion-products.html).
