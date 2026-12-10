# KV62 and Sahure pottery, metals, inlays, painted finishes and coatings

Material keys match the filenames under `templates/materialien`. The native materials contain their textures. Scale the UVs so that one tile covers the stated width. Each material has three portable PNGs: sRGB color, ORM (red = ambient occlusion, green = roughness, blue = metallic) and positive-Y tangent-space normals. Choose materials according to findspot and object. Colors, grain sizes, inclusions and abrasion are visual approximations.

Find numbers and card references follow Howard Carter’s records at the Griffith Institute, Oxford.

## Vessel bodies and sealing clay

- **Sealing clay** (`siegelton`, 50 mm). Unfired, air-dried clay for closures. Groups 36e and 68c and the half fragment by container 37 on Carter card 37/2. For an identified seal, model the stamp, cord impression and fracture on the object.
- **Unglazed vessel clay** (`gefaesston`) and **red burnished pottery** (`rotpolitur`), 72 mm. A matte unglazed body and a red polished surface with locally compacted strokes. References include red cup 15a, group 32 pottery and the explicitly polished red bowl rim on Carter card 40/3. For painted vessels 23/24, build the documented motifs as a separate paint layer over the ceramic body.

## Metals and surface condition

- **Beaten gold sheet** (`goldblech`, 90 mm). Beaten gold on throne 91 and thick gold sheet on fragment 43q(4). Model the sheet edges, overlaps and repoussé figures in the object geometry. Carter card 91/01.
- **Gilded bronze** (`goldbronze`, 60 mm). Opaque gold over bronze with small exposed areas, as on pins 122rrrr. For inlaid gold such as that on bronze serpent 54b, define material boundaries on the mesh or with an object mask from the reference. Use gold leaf for gilding on wood.
- **Solid gold** (`massivgold`, 55 mm) and **gold granulation** (`goldgranulation`, 50 mm). Polished solid gold parts such as buckle 50tt(1), and granulated work on handle 98. The tileable granulation sample supplies relief. At very close range, individual grains along the silhouette may need geometry.
- **Silver corrosion** (`silberkorrosion`, 50 mm). Dark corrosion with traces of metallic reflection for the corroded silver claws of jackal 261. Use `silber` (silver) for lightly tarnished objects.

## Glass, glaze and calcite

- **Indigo, red, turquoise and white glass** (`indigoglas`, `rotglas`, `tuerkisglas`, `weissglas` respectively, 45 mm). Saturated indigo on 32k and 32l, red on amulet 46y, translucent white on 32j and colored inlays on the canopic shrine. Match the light path length and backing of dark inlays to the reference. Use a closed volume for refraction.
- **Light blue and dark blue faience** (`fayencehellblau`, `fayencedunkelblau`, 55 mm). Light and dark glazes over a granular body. Carter cards 90/1 and 91/07 explicitly record color classes. The existing blue-green faience complements these two.
- **Fibrous calcite** (`faserkalzit`, 55 mm). Translucent stone with longitudinal fibers on the throne. Carter card 91/07 calls it “fibrous calcite transparent stone”. Align fibers on the inlay. The native version supports light scattering. The catalog also includes massive, cloudy alabaster.

## Painted finishes and dated coatings

- **Blue, green, red, yellow, white and black mineral paint** (`pigmentblau`, `pigmentgruen`, `pigmentrot`, `pigmentgelb`, `pigmentweiss`, `pigmentschwarz` respectively, 180 mm). Related matte paint layers with separate refinements to color and grain. Sources identify color classes. Establish pigment chemistry for the specific object. Sahure examples include the blue and yellow star ceiling and red preliminary drawing. At KV62, Carter card 21/01 covers multicolored painting, including uncertainty between aged blue and black. Card 80 records white paint. Give object-specific figures, lines and registers their own masks.
- **Conservation wax** (`konservierungswachs`, 90 mm). A conservation paraffin coating over paint. Set the individual base color in the native node **Farbe der Fassung unter dem Film** (color of the paint beneath the film). Davies describes the color changes on chest 21 on Carter card 21/01. Carter documents application on card 21/4. Use this variant for a view dated after the excavation treatment.

## Resins, organic residues and liquid

- **Red and dark resin** (`rotharz`, `dunkelharz`, 45 mm). Compact resin bodies that can take a polish. Examples include red fragments 43q(6), antechamber resin beads and dark bead 43q(2), whose material identification is tentative. For ring 54gg the register leaves resin and amber as alternatives. The working color does not resolve the identification. For the black coating on carved objects use `schwarzharz` (black resin coating).
- **Incense** (`raeucherwerk`, 45 mm). Model color and granular surface for the four incense balls 32t. Botanical composition and exact color are unknown.
- **Vessel residue** (`gefaessrueckstand`, 55 mm). Dark, dry sediment for vessel 20. The appearance represents a residue of undetermined composition.
- **Lamp oil** (`lampenoel`, 60 mm). An oil surface for lamps in the KV62 presentation model. For native transmission, use a thin, closed volume with a modeled meniscus at the rim. The lighting of the walk-through project is an artistic choice.
