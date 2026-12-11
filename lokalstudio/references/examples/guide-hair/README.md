# Five-guide ponytail

[Watch the head turn and the free ends swing (MP4, 2 seconds).](turn.mp4)

Open [ponytail.blend](ponytail.blend) in Blender 5.3. Play frames 1–45 at 24 fps. The mannequin turns its head 43 degrees from frames 5 to 14. The free tail continues swinging while the head holds its final pose. The solid crown represents the gathered hair. The hanging section contains 1,701 strands grown from five editable Bézier guides at 48 hairs/cm².

Reveal **Tail guides** with its eye icon in the Outliner, select it and enter Edit Mode. Move a tip, save a copy and use it as the input to the [hairstyle command](../../garments-and-hair.md#grow-a-hairstyle-from-guide-strands) with [motion.json](motion.json) and a fresh output directory. The same guide edit affects nearby hairs. Set `simulate` to `false` and generate at frame 1 for the still style.

## Playback measurements

The centre guide's generated strand was measured on the reopened scene. Relative to its rigidly attached resting shape, the tip lagged by 27.2 mm along the turn at frame 10. After the head stopped at frame 14, the tip overshot by 17.0 mm at frame 16, swung back by 4.8 mm at frame 21 and finished within 0.05 mm of rest at frame 45. Its root stayed within 0.001 mm of its scalp position at the sampled frames.

## Part the scalp

![Same 400 strands viewed from the front and above. With unrestricted blending, the centre strands stand nearly upright. With a part, the strands on each side lean outwards up to the centre line.](part-comparison.png)

The scalp consists of two rectangular mesh islands that meet at the centre. Each guide starts 10 mm from the part and its tip extends 20 mm outwards. At roots placed 1 mm to either side, the unrestricted tip offsets measured −3.960 mm and +3.960 mm. With `"part_by_islands": true` they measured −20.000 mm and +20.000 mm. Both camera views show the same area-sampled roots on the saved models.
