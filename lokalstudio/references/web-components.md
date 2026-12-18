# Build web sets and share materials with Blender

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Build a web scene from a plan

`web/werkstatt.json` is an editable workshop plan with a workbench, stool, shelf, curtain, book, jug and two plants. Coordinates are in metres with Y up. Render a film directly from a project file.

~~~powershell
node "$skill/web/render.mjs" work/workshop-images 2 12 tracking --plan "$skill/web/werkstatt.json" --radius 4.6 --target "0,.85,0"
~~~

In the local viewer, `?scene=workshop` opens the workshop example. For a plan saved alongside the HTML file, use `?plan=mein-plan.json` (scene plan). Supply a matching static fallback image with `&poster=mein-plan.jpg`.

~~~json
{
  "title": "Potting bench",
  "parts": [
    {"name":"Floor slab","type":"boden","width":4,"depth":4,"material":"limestone"},
    {"name":"Workbench","type":"tisch","width":1.5,"depth":0.9,"height":0.8},
    {"name":"Tablecloth","type":"decke","width":1.5,"depth":0.9,"overhang":0.2,"position":[0,0.8,0]},
    {"name":"Fern","type":"pflanze","height":0.6,"leaves":14,"leaf_shape":"lanzette","position":[0,0.82,0]}
  ],
  "ao": {"resolution":48,"samples":24,"radius":0.55}
}
~~~

Give the scene a `title` (title) and list its `parts` (parts). For each part, choose the `type` (type), a unique `name`, and a `material` such as `limestone`. `position` refers to the base of a standing part or, for a tablecloth, to the tabletop. Set `angle` for rotation about Y in degrees. Use `--omit Fern` to hide the fern in this plan. In the supplied German workshop plan the same part is named `Farn`, so use `--omit Farn` there.

- `stoffbahn` (hanging fabric panel) uses `folds` (number of folds), `fold_depth` (fold depth), `height` (height) and `width` (width).
- `decke` (tablecloth) covers a rectangular surface and drapes over the edges. Specify `depth` for depth and `overhang` for overhang. `beutel` (pouch) has a folded rim.
- `pflanze` (plant) and `ranke` (vine) create stems, leaf stalks, leaves and a pot. Set leaf count with `leaves` and choose `oval`, `lanzette` (lance-shaped) or `herz` (heart-shaped) for `leaf_shape` (leaf shape). `pot_material` selects the pot material. To guide the growth, supply a `path` (path) with at least two local XYZ points.
- `baum` (tree) uses `height` (height), `branches` (branch count), `trunk_material` (trunk material) and `leaf_shape`. `kabel` (cable) follows a `path` with a selectable `radius`.
- Other part types are `tisch` (table), `hocker` (stool), `regal` (shelving unit), `buch` (book), `krug` (jug), `boden` (floor), `block` and `kugel` (sphere). Set the number of shelves with `shelves`.

In a custom three.js application, import `buildParts(scene,plan)` or the individual functions `makePart(part,materials)`, `foldedGeometry` and `leafGeometry` from `web/bauteile.js`. Use the same three.js instance for the application and parts. The import map in the supplied viewer shows how to connect them.

## Contact shadows

`bakeContactAO(receiver,meshes,options)` in `web/kontakt-ao.js` samples the hemisphere above the UV-mapped surfaces of a stationary receiver. A ray counts when it hits geometry within `radius` metres. Closer hits carry more weight. The resulting texture affects ambient lighting, so the scene needs light from its surroundings. Adjust `resolution` and `samples` to control detail and baking time. The scene builds a map for each `boden` component and for the reading-room floor. Use `--omit ao` to render without ambient occlusion. In the reading room, `--omit shadow` removes the sun shadow alone and `--omit contact` removes both contributions.

A custom receiver needs a single AO-compatible material, normals and non-overlapping UVs in the unit square. Bake again after moving or reshaping geometry. The function tests the surface triangles available at bake time. For animated skinning or morph targets, first evaluate the deformed meshes.

## Shared PBR library for Blender and the web

The library includes oak, walnut, brass, steel, bronze, painted iron, limestone, basalt, regolith, linen, wool, foliage, ceramic, glass, water, luminous joints, window strips, engraving and alabaster, plus portrait, architectural and historical artefact materials. `run_tool.py material-families list` (list) prints all current keys. Materials without a native Blender asset are generated at 1024 pixels from the [material recipe](material-studio.md#create-a-material-from-a-recipe) of the same name, listed under `recipe` in `web/materials.json`. The others are sampled from their native Blender asset or from documented surface scans. To vary a library material, copy its recipe with `material-recipe new oak work/oak.json`; the recipe also gives its physical tile size. The six-tile atlas tool remains available for padded UV tiles.

~~~powershell
python "$skill/scripts/run_tool.py" material-families list
python "$skill/scripts/run_tool.py" material-families sample work/materialbibliothek
python "$skill/scripts/run_tool.py" material-families assign work/my-model.blend work/materialplan.json work/mit-material
~~~

`sample` produces a Blender asset library with the current catalogue materials marked as assets, packed textures, a sample board with spheres, a PNG preview and a glTF export. `assign` writes a new Blender file with each material in the requested slot on its target object. Texture-based materials need an active UV map. The native Blender alabaster uses metric object coordinates and includes milky light scattering. Web and glTF use the tileable colour sample, roughness and normal maps. A plan can assign multiple objects and slots.

~~~json
[{"object":"Tabletop","material":"walnut","slot":0},{"object":"Handle","material":"brass","slot":0}]
~~~

Here `object` names the object, `slot` is its material slot, and `material` is a stored key, such as `walnut` or `brass`. For custom web meshes, `await makeMaterials(["walnut","messing"])` from `web/materials.js` returns the materials under those same keys. Blender and web rendering share the base-colour, tangent-space normal and ORM textures. For the recipe materials the web viewer loads a small 256-pixel WebP copy of each map from `web/material-maps/web/` by default; Blender, `sample`, `assign` and `.blend` exports keep the 1024-pixel PNGs. Add `?maps=full` to the viewer address, or call `makeMaterials(names, {fullMaps:true})`, to load the full-size PNGs in the browser. Green stores roughness and blue stores metallic. The luminous joint and window strip have additional emission maps. Transmission, index of refraction and clearcoat are defined in `web/materials.json` for both renderers. Lighting and colour management also affect the final image. Use `python "$skill/scripts/run_tool.py" material-families maps NEW_FOLDER` to regenerate the texture maps from their recipes in a fresh folder; one run writes the full-size PNGs and the web set in its `web/` subfolder.
