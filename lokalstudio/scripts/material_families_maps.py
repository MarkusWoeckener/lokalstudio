"""Generate the library's tileable base color, ORM, normal and emissive textures.

Recipe materials get two sets: full-size PNGs for Blender and exports, and a small WebP set in `web/`
that the three.js viewer loads by default (see `WEB_SIZE`).
"""

from pathlib import Path
import shutil

from PIL import Image

import material_recipe

LIBRARY_SIZE = 1024
# Chosen by measurement (issue #162): 256 px WebP keeps the workshop scene near its old load size
# and showed no visible difference from the 1024 px maps at viewer distance.
WEB_SIZE = 256
WEB_QUALITY = 90
WEB_FOLDER = "web"
SHIPPED = Path(__file__).resolve().parents[1] / "web" / "material-maps"


def web_map(source, target, size=WEB_SIZE):
    """Write a downscaled WebP copy of one full-size map; browsers load WebP without extra plugins."""
    with Image.open(source) as image:
        small = image.convert("RGB").resize((size, size), Image.Resampling.LANCZOS)
    small.save(target, "WEBP", quality=WEB_QUALITY, method=6)


def generate(palette, directory):
    directory = Path(directory)
    web = directory / WEB_FOLDER
    web.mkdir(exist_ok=True)
    for name, spec in palette.items():
        if spec.get("blender_asset"):
            # These portable maps are sampled from the native material.
            for kind in ("color", "orm", "normal"):
                filename = f"{name}-{kind}.png"
                shutil.copyfile(SHIPPED / filename, directory / filename)
            continue
        if not spec.get("recipe"):
            raise ValueError(f"Library material {name} needs a recipe or a native Blender asset.")
        recipe = material_recipe.load(material_recipe.TEMPLATES / f"{spec['recipe']}.json")
        kinds = ["color", "orm", "normal"] + (["emission"] if spec.get("emission") else [])
        material_recipe.write_maps(recipe, LIBRARY_SIZE, directory, prefix=name, kinds=kinds, describe=False,
                                   occlusion=False)
        for kind in kinds:
            web_map(directory / f"{name}-{kind}.png", web / f"{name}-{kind}.webp")
