# Skin, eyes and hair

Each file under `templates/materialien` contains one marked material. The Blender files are self-contained. Each set in `web/werkstoffkarten` includes sRGB color, ORM (red = ambient occlusion, green = roughness, blue = metallic) and a positive-Y tangent-space normal map. Read ORM and normals as data. The eye texture represents the inner colored surface. The hair texture approximates an opaque UV-mapped surface. Add individual strands and the cornea as geometry in the target project.

## Skin

`haut.blend` (key `haut`, skin) uses the metrically scaled skin fields, pores, local roughness and Principled subsurface scattering of the hand study’s **01 · Haut und Nagelbett** (skin and nail bed) material. Set the base tone with the two end colors in **Hautton** (skin tone). **Pigmentfarbe** (pigment color) controls the darker islands. Adjust roughness, scattering and relief separately. The scattering scale is 1.15 mm. Use meters for the scene and apply mesh scale. Add creases and anatomical regions to the target model. One tile of the portable skin texture represents about 32 mm of skin.

The test mesh is the modified **Rechte Hand** (right hand) from the hand study. It derives from [*Male Hand* by Lassi Kaukonen (thesidekick)](https://sketchfab.com/3d-models/male-hand-26b30d91fa114254a8defeca49042434), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The studio template changes the finger pose, tendons and forearm termination. Geometric displacement produces the hand lines on the sample plate. The fingertips use the template’s finger-pad mask and local UV axes. Inside the mask, fine open-sided arcs replace the general grooves and photograph-derived crease relief. Both cheek samples use the unmodified catalog material for their fine furrows, pores, pigmentation and scattering. The native skin file contains the material alone, without the scan or photographic color.

## Eye

For `auge` (eye), choose **File → Append → augenmodell.blend → Collection**, then append **Auge · Bulbus und Hornhaut** (eye, globe and cornea). The globe is 24 mm in diameter. Local +Z points along the line of sight. Rotate or scale both objects together. The globe carries the sclera, iris and pupil. The slightly recessed iris sits behind a convex, closed corneal shell with its own thickness. The front surface refracts against air at IOR 1.376. The back uses the ratio between the modeled indices of the cornea and aqueous humor (1.376 / 1.336 ≈ 1.030). Highlights form on the shell. Use Cycles to assess refraction.

When appending the material alone, use orthographic front UV projection on the front of the globe. Center the iris in the UV square and give it 48.5% of the square’s width. Map the back of the globe to the outer scleral region. Connect the portable normal map only to the inner layer.

The front of the cornea is a continuously convex spherical cap with a 7.8 mm radius of curvature. In the test plate, all lights remain visible to glossy and transmission rays. The two bright rectangles in the final close-up correspond to the two rectangular lights. Increasing a light’s apparent size enlarges its reflection on the cornea.

## Hair

For `haar` (hair), use **File → Append → straehnenproben.blend → Collection** to append the sample collection. It has separate scalp, eyebrow and beard patches with different growth directions, lengths, diameters and taper. Each has a curved skin support and can serve as a starting point for a groom.

Assign the material to actual hair curves in Cycles. The hair node uses melanin to calculate reflection and transmission through individual fibers. The endpoints in **Ansatz bis Spitze** (root to tip) set pigmentation along the hair. **Random Color** and **Random Roughness** vary individual hairs. The beard has two optional per-hair curve attributes. **Bartpigment** (beard pigment) increases melanin, and **Bartrauheit** (beard roughness) increases longitudinal roughness. Missing attributes add zero. The base color is chestnut brown. Align UV hair cards along V. The portable surface material has no opacity mask.
