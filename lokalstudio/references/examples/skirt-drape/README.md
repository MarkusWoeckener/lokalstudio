# Waist-pinned skirt

Open [the soft skirt](soft.blend) or [the firm skirt](firm.blend) in Blender. Select **Skirt** and enter Edit Mode to alter the folds. Both files were saved in Blender 5.3. The soft skirt hangs closer to the form and has more, narrower folds. The firm skirt flares out in broad folds.

![Same camera and pose. The soft skirt on the left hangs lower with tighter folds. The firm skirt on the right has a wider silhouette.](comparison.jpg)

To repeat the comparison, use [the prepared cut](cut.blend) as the input to the [drape command](../../en/modellbau.md#drape-a-garment-under-gravity). Run once with [soft.json](soft.json) and once with [firm.json](firm.json), using a new output folder each time. Only the angular bending stiffness changes.

## Cut and solver settings

The waist is 1.083 m above the origin. The flared cut has 64 vertices around each of 21 rings, with about 24 mm between rings along the fabric. The top 64 vertices form the Waist pin group. The simulation uses gravity of 9.81 m/s² at 24 fps, eight solver steps per frame, four collision iterations, 3 mm body and cloth collision margins and 4 mm self-collision distance.

Settling requires eight consecutive frames in which every vertex moves at most 0.5 mm per frame, within a limit of 240 frames. The pin drift tolerance is 0.1 mm. The final triangle surfaces are checked against the closed body, including crossings through face interiors. The body penetration tolerance is 1 mm.

## Measurements on the two saved meshes

- **Soft, stiffness 0.1.** Settled at frame 198. The hem dropped 150.5 mm on average and had 16 radial peaks.
- **Firm, stiffness 8.** Settled at frame 77. The hem dropped 129.2 mm on average and had 7 radial peaks.

Each radial peak is a hem vertex farther from the vertical axis than both neighbours. Both meshes had zero measured pin drift and zero observed penetration. Both reopened with editable vertices and retained their shape when the frame changed.
