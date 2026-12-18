# Library materials from recipes (issue 138)

`before-after.jpg`: the 18 catalog materials without a native Blender asset, rendered in Cycles with the same
camera, area light, UV spheres and catalog settings (IOR, transmission, clearcoat, emission). Top: the earlier
128-pixel maps from overlapping sine waves. Bottom: the 1024-pixel maps generated from
`lokalstudio/templates/material-recipes/<name>.json`. One map repeat covers one UV unit in both.

Load size of the web maps:

| | Before | After |
| --- | --- | --- |
| Maps of the 18 materials | 0.69 MB | 43.2 MB |
| Web viewer `index.html?scene=workshop` (all transferred files) | 1.25 MB | 23.4 MB |
