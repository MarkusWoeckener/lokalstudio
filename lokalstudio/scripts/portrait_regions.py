"""Facial regions for likeness corrections, shared by the command line and Blender."""

VIEWS = ("front", "profile", "oblique")
# Default support radius of a correction, as a fraction of the subject height.
REGIONS = {
    "forehead": .12, "brow": .07, "eye": .05, "nose": .08, "cheek": .09, "upper_lip": .045,
    "lower_lip": .045, "mouth": .06, "chin": .07, "jaw": .10, "ear": .06, "cranium": .18,
    "neck": .10,
}
# Regions centred on the facial midline. A profile correction of one of these
# acts on the midline, not on whichever side of the face the profile camera sees.
MIDLINE = {"forehead", "nose", "upper_lip", "lower_lip", "mouth", "chin"}
