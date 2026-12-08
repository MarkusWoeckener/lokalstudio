# Modular wall joins

The [source project](kit.blend) contains three separate textured meshes and their cameras. The [placement plan](joins.json) assembles a straight wall, a 90° corner and a doorway. The installed skill reopened the [assembled model](assembly/modell.blend) in Blender 5.3.0 and compared four corresponding corners at each join.

Both joins are within the project's 0.5 mm tolerance. The largest corner-to-corner distances are 0.00001 mm at Straight–Corner and 0.00013 mm at Corner–Doorway. Moving the doorway 6 mm along world Y produces a measured 6.00010 mm deviation at Corner–Doorway and exit code 2. Straight–Corner still passes. The reports record the SHA-256 hashes of the model and both close-ups for the [assembled](assembly/befund.json) and [offset](offset/befund.json) cases.

![The three assembled modules, with the doorway in the returning wall](assembly.png)

Each close-up spans 1.2 m across 800 pixels. The join runs down the middle. The horizontal mortar courses continue across [Straight–Corner](assembly/join-01.png). At [Corner–Doorway](assembly/join-02.png) they jump by 80 mm, about 53 pixels. The doorway has a deliberate texture offset even when the geometry fits.

From this folder run `python "$skill/scripts/run_tool.py" model-builder modular-joins kit.blend joins.json result` with a fresh output folder. To repeat the fault case, change the doorway's Y position from 1 to 1.006 metres and use another output folder.
