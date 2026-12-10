# 3D print export and geometry checks

The [socket STL](fitting/part-1.stl) and [pin STL](fitting/part-2.stl) share an assembly origin. Import them in millimetres. Blender 5.3.0 ran the installed Windows ZIP's `model-builder print-export` command from a separate project directory and reimported every binary STL. Each report identifies the measured files by SHA-256.

- [Passing export and measurements](fitting/befund.json). The socket measures 20 × 20 × 10 mm with a 2.00 mm wall. The 15 × 15 × 10 mm pin leaves a 0.50 mm gap. The limits are 0.02 mm dimensional tolerance, 1.20 mm wall and 0.40 mm clearance. The solidified tab and rotated 2 mm gauge also pass. This scene uses metres.
- [Fault report](faulty/befund.json). In the millimetre scene, the socket wall is 0.50 mm, the pin leaves only 0.20 mm clearance and is 1.00 mm too short. The tab is open. The 0.75 mm strip far from the origin also fails the wall limit. The command keeps the files and exits with status 2.

The [acceptance test](../../blender_print_export.py) builds both source projects and runs the public command. The [project guide](../../../lokalstudio/references/model-building.md#export-parts-for-3d-printing) describes the plan and the measurement method.
