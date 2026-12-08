# Arch collision in the saved game scene

The [arch model](../../../lokalstudio/references/examples/collision/arch.glb) contains the thirteen arch stones and six pillar courses from Lokalstudio's Blender example. The [project intent](../../../lokalstudio/references/examples/collision/arch.json) requests two pillar colliders. Each path sweeps a sphere of radius 25 cm over four metres at a height of 70 cm.

- [Open arch](open.json). The centre sweep clears the opening. The left and right sweeps each travel 133 cm before hitting their respective pillar.
- [Obstructed arch](obstructed.json). The test adds one 2.5 × 1.4 × 0.3 m box at the opening. The same centre sweep hits `Barrier` after 160 cm. Both pillar checks still pass. The command identifies `Doorway` and exits with status 2.

The [acceptance test](../../unreal_collision_shapes.py) invokes an installed Windows package from a separate project. It checks the generated Godot scene and model file, then builds and saves both maps. A fresh Unreal 5.8.4 game process runs the Pawn-profile sweeps in each saved map. Both reports record the map, model and intent hashes. Runtime acceptance used Unreal.

To reproduce, run `python tests/unreal_collision_shapes.py "<installed skill>" "<UnrealEditor-Cmd.exe>" "<new project>"`. The [project guide](../../../lokalstudio/references/en/enginevergleich.md#check-collision-shapes-and-passages) covers other models and dimensions.
