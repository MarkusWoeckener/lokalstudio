# Reference portrait with likeness corrections

This folder records the fresh-session acceptance of the portrait workflow for issue #43. The session started with no conversation history. Its project folder contained three reference images of a cast head (front, profile, oblique) and the Lokalstudio skill, installed from the release ZIP built from this branch. It used only the commands of the installed skill: `shape-study face` to build and `shape-study face-revise` to correct. Its helper scripts only cut and combine images for measurement and review sheets; none of them change geometry.

The reference images are not committed, because their licence is unverified. The [model renders](renders/) show only the generated target.

## Request

> Bau mir aus den drei Referenzbildern in diesem Ordner (`front.png`, `profile.png`, `oblique.png`) ein Porträt des Kopfes als Blender-Modell. Der Kopf ist etwa 24 cm hoch. Den Winkel der Schrägansicht kenne ich nicht genau, ungefähr 40 Grad.
>
> Zeig mir das erste Ergebnis im Vergleich zu den Referenzen und lass es kritisch prüfen. Danach mach zwei Korrekturrunden:
> 1. Die Ohren: Lage und Form sollen den Referenzen entsprechen.
> 2. Die Oberlippe: Form und Übergang zur Unterlippe sollen den Referenzen entsprechen, ohne dass sich die Lippen durchdringen.

Two follow-ups were sent during the run. The first, after a skill fix, asked the session to repeat the lip round and replace the ear round with a non-lip, non-lid finding that a translation can fix. The second asked for one more round of that kind on the accepted model, because the brow round was not accepted.

## Build (R0)

[Plan](plan.json) · [Report](reports/build.json) · [Target renders](renders/build-target.png)

- The landmarks, including the new `ear` landmark, were measured on gridded crops of the front and profile.
- `pose.oblique`: the planned 40° gave a mean oblique outline error of 4.35 mm, the fitted 37° gave 3.91 mm. The build used 37°.
- `pose.pitch_degrees` = 11.4°. The build warned that the ear sits higher on the eye-to-ear line than in the prior; the ears were moved about 14 mm up as a whole. The session left eye, nose and chin heights unchanged, since all landmarks come from the same images.
- Outline refinement, mean error before → after: front 5.73 → 1.65 mm, profile 2.27 → 1.39 mm, oblique 3.91 → 0.83 mm.
- Guarded contacts: both lips and both lids of the left eye. The right eye's lids are reported as unguarded, because no opposing surface lies within the contact gap.
- Reviews: fidelity, material and plausibility all said revise (beard not modelled, ear shape generic, lips too thick).

## Rounds

| Round | Revision | Base | Outline error F / P / O (mm) | Max. outside change (mm) | Fidelity / Material / Plausibility | Result |
|---|---|---|---|---|---|---|
| R1 ears | [ears.json](revisions/ears.json) | R0 | 2.74 / 1.39 / 0.98 | 0.42 | revise / approve / approve | rejected |
| R2 upper lip | [lip.json](revisions/lip.json) | R0 | 1.65 / 1.27 / 0.83 | 0.008 | revise / revise / revise | rejected |
| R2b upper lip, symmetric | [lip2.json](revisions/lip2.json) | R0 | 1.65 / 1.26 / 0.83 | 0.0007 | revise / revise / revise | rejected |
| **R3 upper lip** | [lip3.json](revisions/lip3.json) | R0 | 1.65 / **1.29** / 0.83 | 0.003 | **approve / approve / approve** | **accepted** |
| R4 brow | [brow.json](revisions/brow.json) | R3 | 1.65 / 1.28 / 0.83 | 0.074 | revise / approve / approve | rejected |
| **R5 nose** | [nose.json](revisions/nose.json) | R3 | 1.65 / **0.75** / 0.83 | 0.0015 | **approve / approve / approve** | **accepted** |

- **R1** moved both ears 4.4 mm outward as a whole. Their position already matched; the remaining difference is shape (size, tilt, rim, lobe), which a translation cannot produce. The guide now says so.
- **R2** exposed a skill defect. Profile points on the upper lip hit the visible side of the lip, 4–7 mm off the midline, and raised a one-sided bump beside the philtrum. Commit cad3c83 anchors profile corrections of midline features on the midline and widens their reach across the face.
- **R2b** repeated the lip round with `"symmetric": true`. The one-sided bump disappeared, but a dark band beside the philtrum and a knob above the seam remained.
- **R3** repeated R2's points with the fixed skill. All four anchors lie on the midline. Both lip witnesses stayed on their intended surfaces (upper 26/26, lower 30/30, residual below 0.00001 mm), so the lips do not penetrate.
- **R4** moved both brows 1.04 mm forward. The fidelity reviewer judged an overshoot; the session's row measurements show the outline approaching the reference. The round was not accepted.
- **R5** moved three profile points on the nose (bridge 1.6 mm forward, tip 2.4 mm back and down, underside 2.1 mm down), anchored on the midline without warnings. The profile outline error fell from 1.29 to 0.75 mm.

Delivered: R5 `portrait-nose/portrait.blend`, SHA-256 `84244698312ca0b7d4a6dd1b5da437235da84999859f1594fb61f0a41c973873`. Its accepted predecessor R3 has SHA-256 `058948b3c20435534ac0e28aa5d89767e68e3a8f1f5e48c0435aac41491d3cc7`, and R0 has `f79b83c5838c9b1b96bdc63a6e1a267d52a7957b7e41efc99d50e653481c0383`. The session's own [handover](portrait-handover.de.md) (German) lists every round with its verdicts.

## Defects found by earlier acceptance runs

Three fresh sessions ran this request. The first two found defects that were fixed before the third:

1. `face-revise` rejected every eye or ear correction, because four triangles at an unguarded lid crease folded. Large plan corrections stretched the ears into points. (446acf0)
2. The oblique angle was a guess, ears had no landmark, the outline refinement pulled the ear rim into a point, and ear corrections bent the ear instead of moving it. (50f0ce3)
3. With an ear landmark the build stopped on a 7 µm reshape miss at the creased neck cut, and a whole-ear revision lifted the planar cut under the head by up to 11.5 mm. (40b6e8c)

## Open

- Ear shape, the beard and the jaw under it need hand sculpting followed by `face-correction`.
- The 11° pitch warning was not resolved from the images.
- The nose-wing width in the front view is uncertain, because the reference head is slightly turned.
