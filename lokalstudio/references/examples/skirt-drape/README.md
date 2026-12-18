# Waist-pinned skirt

Open [the soft skirt](soft.blend) or [the firm skirt](firm.blend) in Blender. Select **Skirt** and enter Edit Mode to alter the folds. Both files were saved in Blender 5.3. The soft skirt hangs closer to the form and has more, narrower folds. The firm skirt flares out in broad folds.

![Same camera and pose. The soft skirt on the left hangs lower with tighter folds. The firm skirt on the right has a wider silhouette.](comparison.jpg)

To repeat the comparison, use [the prepared cut](cut.blend) as the input to the [drape command](../../garments-and-hair.md#drape-a-garment-under-gravity). Run once with [soft.json](soft.json) and once with [firm.json](firm.json), using a new output folder each time. Only the angular bending stiffness changes.

## Cut and solver settings

The waist is 1.083 m above the origin. The flared cut has 64 vertices around each of 21 rings, with about 24 mm between rings along the fabric. The top 64 vertices form the Waist pin group. The simulation uses gravity of 9.81 m/s² at 24 fps, eight solver steps per frame, four collision iterations, 3 mm body and cloth collision margins and 4 mm self-collision distance. These are the settings of the standard quality. The preview uses five steps and two collision iterations, and the final quality uses 16 steps and six collision iterations.

Settling requires eight consecutive frames in which every vertex moves at most 0.5 mm per frame, within a limit of 240 frames. The preview accepts four frames at 1 mm within 160 frames, and the final quality requires twelve frames at 0.25 mm within 360 frames. The pin drift tolerance is 0.1 mm. The final triangle surfaces are checked against the closed body, including crossings through face interiors. The body penetration tolerance is 1 mm.

## Measurements on the two saved meshes

- **Soft, stiffness 0.1.** Settled at frame 198. The hem dropped 150.5 mm on average and had 16 radial peaks.
- **Firm, stiffness 8.** Settled at frame 77. The hem dropped 129.2 mm on average and had 7 radial peaks.

Each radial peak is a hem vertex farther from the vertical axis than both neighbours. Both meshes had zero measured pin drift and zero observed penetration. Both reopened with editable vertices and retained their shape when the frame changed.

## Paint a softer waistband

Use the same [cut](cut.blend) with the [hard waistband plan](hard-waist.json) and the [graded waistband plan](graded-waist.json). Both select the same skirt and body at bending stiffness 8. Each of the four upper rings has 64 vertices. The hard waistband pins all four rings at weight 1. The graded waistband uses weights 1, 0.6, 0.3 and 0.1 from the waist down. The next ring has explicit weight 0 and the rest of the skirt is unassigned.

![The settled skirt from the same camera. On the left, the hard waistband holds a smooth band below the waist. On the right, folds rise closer to the waist and the hem hangs slightly lower.](waistbands.jpg)

In Blender 5.3 the hard waistband settled at frame 82 and the graded waistband at frame 77. Both had 0.0 mm full-weight anchor drift and 0.0 mm observed body penetration. On the graded skirt the three partially weighted rings dropped an average of 1.8, 7.2 and 13.4 mm respectively. The zero-weight ring dropped 19.9 mm and the unassigned hem dropped 128.8 mm. On the hard skirt the first four rings held, the zero-weight ring dropped 5.7 mm and the hem dropped 124.5 mm.
