"""Register a project's portrait references, then build, revise or reproject its editable portrait."""
import json
import sys
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from portrait_regions import REGIONS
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
    if not isinstance(plan.get("refine", True), bool):
        raise ValueError("Set refine to true or false.")
    check_landmarks(plan["landmarks"])
    plan["corrections"] = check_corrections(plan.get("corrections", []))
    return plan


def check_landmarks(landmarks):
    for name, value in landmarks.items():
        if (not isinstance(value, list) or len(value) != 3
                or not all(type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 1 for v in value)):
            raise ValueError(f"Landmark {name} needs [front x, profile x, height], each between 0 and 1 "
                             "of the tight silhouette rectangle.")


def check_on_silhouettes(landmarks, front, profile, tolerance=.03):
    """Reject a landmark whose front or profile position falls outside the subject."""
    outside = []
    for name, (front_x, profile_x, height) in landmarks.items():
        for label, mask, x in (("front", front, front_x), ("profile", profile, profile_x)):
            pixels = np.asarray(mask) >= 128
            row = min(pixels.shape[0] - 1, max(0, round((1 - height) * (pixels.shape[0] - 1))))
            reach = max(1, round(tolerance * pixels.shape[1]))
            column = round(x * (pixels.shape[1] - 1))
            band = pixels[max(0, row - reach):row + reach + 1, max(0, column - reach):column + reach + 1]
            if not band.any():
                outside.append(f"{name} ({label})")
    if outside:
        raise ValueError("These landmarks fall outside the registered silhouette: " + ", ".join(outside)
                         + ". Measure them inside the tight silhouette rectangle of each view.")


def check_corrections(corrections):
    """Validate matched view points, given as fractions of the 512-pixel comparison images."""
    if not isinstance(corrections, list):
        raise ValueError("Give corrections as a list.")
    for number, item in enumerate(corrections, 1):
        if not isinstance(item, dict):
            raise ValueError(f"Correction {number} must be an object.")
        if item.get("region") not in REGIONS:
            raise ValueError(f"Correction {number}: choose region from " + ", ".join(REGIONS) + ".")
        if item.get("view") not in VIEWS:
            raise ValueError(f"Correction {number}: choose view from front, profile or oblique.")
        for key in ("model", "reference"):
            point = item.get(key)
            if (not isinstance(point, list) or len(point) != 2
                    or not all(type(v) in (float, int) and math.isfinite(v) and 0 <= v <= 1 for v in point)):
                raise ValueError(f"Correction {number}: {key} needs [x, y] as fractions of the matched image, "
                                 "measured from its top left corner.")
        radius = item.get("radius_m")
        if radius is not None and (type(radius) not in (float, int) or not 0 < radius < 1):
            raise ValueError(f"Correction {number}: radius_m must be a positive distance in metres.")
        if not isinstance(item.get("symmetric", False), bool):
            raise ValueError(f"Correction {number}: symmetric must be true or false.")
    return corrections


def read_revision(path):
    revision = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(revision, dict) or not isinstance(revision.get("finding"), str) or not revision["finding"].strip():
        raise ValueError("Record the user's finding in the revision.")
    if not revision.get("corrections"):
        raise ValueError("A revision needs at least one correction.")
    check_corrections(revision["corrections"])
    return revision


def comparison(output, stages=STAGES):
    sheet = Image.new("RGB", (SIZE * len(VIEWS), (SIZE + 42) * len(stages)), "#20242b")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 23)
    except OSError:
        try:
            font = ImageFont.truetype("arial.ttf", 23)
        except OSError:
            font = ImageFont.load_default()
    overlap = {}
    for col, view in enumerate(VIEWS):
        mask = None
        if "reference" in stages:
            with Image.open(output / f"reference-{view}.png") as reference:
                mask = np.asarray(reference.getchannel("A")) >= 128
        overlap[view] = {}
        for row, stage in enumerate(stages):
            x, y = col * SIZE, row * (SIZE + 42)
            with Image.open(output / f"{stage}-{view}.png") as image:
                rgba = image.convert("RGBA")
                if stage != "reference":
                    actual = np.asarray(rgba.getchannel("A")) >= 128
                    if not actual.any():
                        raise ValueError(f"The {stage} is invisible in the {view} render. Check its collection and camera.")
                    if mask is not None:
                        overlap[view][stage] = round(float((mask & actual).sum() / (mask | actual).sum()), 4)
                background = Image.new("RGB", rgba.size, "#777777")
                background.paste(rgba, mask=rgba.getchannel("A"))
                sheet.paste(background, (x, y + 42))
            draw.text((x + 12, y + 7), f"{stage.replace('-', ' ').title()} / {view.title()}", font=font, fill="white")
    sheet.save(output / "comparison.jpg", quality=93)
    return overlap


def build_portrait(path, output, scratch):
    from shape_study import silhouette_mesh

    plan = read_plan(path)
    views = {name: read_view(path.parent, plan[name]) for name in VIEWS}
    check_on_silhouettes(plan["landmarks"], views["front"][1], views["profile"][1])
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


def revise_portrait(blend, revision_path, output):
    read_revision(revision_path)
    run_blender("portrait_blender.py", ["revise", output, revision_path], blend)
    write_comparison(output)


def correct_portrait(blend, output, *, full=False):
    run_blender("portrait_blender.py", ["rebuild" if full else "rerun", output], blend)
    write_comparison(output)


def write_comparison(output):
    report_path = output / "portrait.json"
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["silhouette_iou"] = comparison(output)
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    for warning in report.get("warnings") or (report.get("refinement", {}).get("corrections") or {}).get("warnings", []):
        print("Warning:", warning, file=sys.stderr)
