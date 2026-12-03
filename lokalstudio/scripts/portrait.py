"""Register a project's portrait references and run its Blender face study."""
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from studio import run_blender


VIEWS = ("front", "profile", "oblique")
STAGES = ("reference", "blockout", "sculpt", "target")
SIZE = 512


def read_view(directory, view):
    """The alpha channel or an explicit white-on-black mask defines the registration."""
    with Image.open(directory / view["image"]) as image:
        rgba = image.convert("RGBA")
        if "mask" in view:
            with Image.open(directory / view["mask"]) as mask:
                silhouette = mask.convert("L")
        elif "A" in image.getbands() or "transparency" in image.info:
            silhouette = rgba.getchannel("A")
        else:
            raise ValueError(f"Supply an alpha channel or a separate mask for {view['image']}.")
    if silhouette.size != rgba.size:
        raise ValueError("A portrait mask must have the same dimensions as its reference.")
    silhouette = silhouette.point(lambda value: 255 if value >= 128 else 0)
    if silhouette.getextrema() == (255, 255):
        raise ValueError(f"The silhouette fills the entire rectangle. Supply a cutout mask for {view['image']}.")
    bounds = silhouette.getbbox()
    if bounds is None or min(bounds[2] - bounds[0], bounds[3] - bounds[1]) < 8:
        raise ValueError("The portrait reference needs a visible subject.")
    rgba.putalpha(silhouette)
    return rgba.crop(bounds), silhouette.crop(bounds)


def read_plan(path):
    plan = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(plan, dict):
        raise ValueError("Expected a portrait project JSON object.")
    height = plan.get("height_m")
    if type(height) not in (float, int) or not math.isfinite(height) or height <= 0:
        raise ValueError("Specify a positive height_m in metres.")
    angle = plan.get("oblique_degrees")
    if type(angle) not in (float, int) or not math.isfinite(angle) or not 0 < abs(angle) < 90:
        raise ValueError("Specify the signed oblique camera angle between front and profile.")
    for view in VIEWS:
        if not isinstance(plan.get(view), dict) or not isinstance(plan[view].get("image"), str):
            raise ValueError(f"Supply {view}.image for the portrait study.")
    if not isinstance(plan.get("landmarks"), dict) or not isinstance(plan.get("evidence"), dict):
        raise ValueError("Supply landmarks and evidence as named objects in the portrait plan.")
    for feature in ("nose", "lips", "cheeks", "uncertain_depth"):
        if not isinstance(plan.get("evidence", {}).get(feature), str) or not plan["evidence"][feature].strip():
            raise ValueError(f"Record the project's reference observation for {feature}.")
    return plan


def comparison(output):
    sheet = Image.new("RGB", (SIZE * len(VIEWS), (SIZE + 42) * len(STAGES)), "#20242b")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 23)
    except OSError:
        font = ImageFont.load_default()
    overlap = {}
    for col, view in enumerate(VIEWS):
        with Image.open(output / f"reference-{view}.png") as reference:
            mask = np.asarray(reference.getchannel("A")) >= 128
        overlap[view] = {}
        for row, stage in enumerate(STAGES):
            x, y = col * SIZE, row * (SIZE + 42)
            with Image.open(output / f"{stage}-{view}.png") as image:
                rgba = image.convert("RGBA")
                if stage != "reference":
                    actual = np.asarray(rgba.getchannel("A")) >= 128
                    if not actual.any():
                        raise ValueError(f"The {stage} is invisible in the {view} render. Check its collection and camera.")
                    overlap[view][stage] = round(float((mask & actual).sum() / (mask | actual).sum()), 4)
                background = Image.new("RGB", rgba.size, "#777777")
                background.paste(rgba, mask=rgba.getchannel("A"))
                sheet.paste(background, (x, y + 42))
            draw.text((x + 12, y + 7), f"{stage.title()} / {view.title()}", font=font, fill="white")
    sheet.save(output / "comparison.jpg", quality=93)
    return overlap


def build_portrait(path, output, scratch):
    from formstudie import silhouette_mesh

    plan = read_plan(path)
    views = {name: read_view(path.parent, plan[name]) for name in VIEWS}
    # One pixels/metre scale for all stages. Each reference spans the specified crown-to-base height.
    widest = max(mask.width / mask.height for _, mask in views.values())
    span = max(1.0, widest) * 1.08
    plan["camera_span_m"] = plan["height_m"] * span
    for name, (image, mask) in views.items():
        size = (max(1, round(SIZE * mask.width / mask.height / span)), max(1, round(SIZE / span)))
        reference = Image.new("RGBA", (SIZE, SIZE))
        reference.paste(image.resize(size, Image.Resampling.LANCZOS),
                        ((SIZE - size[0]) // 2, (SIZE - size[1]) // 2))
        reference.save(output / f"reference-{name}.png")
        if name in ("front", "profile"):
            mask_path = scratch / f"{name}-mask.png"
            mask.resize((max(2, round(256 * mask.width / mask.height)), 256),
                        Image.Resampling.NEAREST).save(mask_path)
            plan[f"{name}_mask"] = str(mask_path)
    vertices, faces = silhouette_mesh(SimpleNamespace(front=Path(plan["front_mask"]), seite=Path(plan["profile_mask"]),
                                                      raster=80, hoehe=plan["height_m"], maske="hell"))
    blockout = scratch / "blockout.npz"
    np.savez(blockout, vertices=vertices, faces=faces)
    registered = scratch / "registered.json"
    registered.write_text(json.dumps(plan), encoding="utf-8")
    run_blender("portrait_blender.py", ["build", output, registered, blockout])
    write_comparison(output)


def write_comparison(output):
    report_path = output / "portrait.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["silhouette_iou"] = comparison(output)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
