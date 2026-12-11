# Standing and seated body poses

Open [the measured Blender scene](modell.blend). In **Body poses**, frame **1** is standing and frame **2** is seated. The generated armature and its keyframes remain editable. The [four matched views](poses.jpg) show the same body from the front and at an oblique angle.

Blender 5.3.0 reopened the output of the installed Windows ZIP. The 1.74 m [practice sculpt and landmarks](../../../lokalstudio/references/examples/body-poses/) use the CC0 MakeHuman HM08 body surface. Maximum neutral deviation was 0.000125 mm against a 0.1 mm limit. All six standing regions retained 100% of their volume to the displayed precision. In the seated pose:

| Joint | Left volume retained | Right volume retained |
| --- | ---: | ---: |
| Hip | 99.81% | 99.78% |
| Knee | 85.98% | 85.98% |
| Shoulder | 96.56% | 96.56% |

All six regions met the project's 80–120% range. Both poses had zero collapsed faces at the 10% area threshold. The [regression test](../../blender_body_poses.py) then compressed the left knee in the reopened mesh. The same check reported 144 collapsed faces at that knee and 0.07% of its original regional volume. The other five joints passed.

[Detailed measurements](befund.json) · [Command and measurement method](../../../lokalstudio/references/garments-and-hair.md#pose-a-humanoid-body)
