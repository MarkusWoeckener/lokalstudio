"""Generate the library's tileable base color, ORM, normal and emissive textures."""

from pathlib import Path
import shutil

import material_recipe

LIBRARY_SIZE = 1024
SHIPPED = Path(__file__).resolve().parents[1] / "web" / "material-maps"


def generate(palette, directory):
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
        material_recipe.write_maps(recipe, LIBRARY_SIZE, Path(directory), prefix=name, kinds=kinds, describe=False,
                                       occlusion=False)
