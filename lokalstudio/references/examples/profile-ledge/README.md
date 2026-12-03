# Elliptical instrument casing

The drawing calls for an elliptical casing 180 mm long, 112 mm wide and 36 mm high. A 7 mm ledge runs around the casing at a height of 13 mm. Its two corners should read as narrow, continuous highlights. The tolerance for the outline and ledge is 0.5 mm. [Dimensioned reference stations and final controls](casing.json)

[Open the editable casing](casing.blend) or [inspect the matched views](comparison.jpg). The cage has 240 vertices in 15 named loops, with Catmull–Clark subdivision at level 3. The two full views share the camera and lighting. In the lower crops the upper line is the foot of the shoulder and the lower line is the lip.

With 2.8 mm support spacing and zero crease, the front lip rounds back 0.660 mm from its ideal corner along the 45° bisector. Moving the supports to 0.6 mm reduces that distance to 0.141 mm. Giving the lip and shoulder-root edges a crease of 0.65 reduces it again to 0.018 mm. The close-ups show the broad reflection narrowing after the first edit and the final crisp boundary after the second. The visible shoulder carries a continuous highlight around the crown. No localized pinch or dent was visible in the reviewed area.

After reopening the final scene in Blender 5.3, the evaluated bounds measured 180.000 × 112.000 × 36.000 mm. Horizontal rays at 720 equally spaced ellipse parameters measured at most 0.032 mm of outline error against the mathematical ellipse. Along those same outward normals, the distance from the skirt at Z = 6.5 mm to the upper wall at Z = 20.667 mm ranged from 6.973 to 7.017 mm.
