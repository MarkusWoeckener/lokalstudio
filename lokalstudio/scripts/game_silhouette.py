"""Compare opaque project-camera masks on their original pixel grid."""

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage


def read_mask(path):
    with Image.open(path) as image:
        return np.asarray(image.getchannel("A")) >= 128


def boundary(mask):
    # The edge of the frame itself is not a geometric contour.
    return mask & ~ndimage.binary_erosion(mask, border_value=1)


def maximum_distance(edge, other):
    if edge.any() and other.any():
        return round(float(ndimage.distance_transform_edt(~other)[edge].max()), 3)
    return None


def compare_masks(folder, screen):
    masks = screen["masks"]
    source = read_mask(folder / masks["source"])
    screen["resolution_px"] = list(source.shape[::-1])
    edge = boundary(source)
    holes, _ = ndimage.label(ndimage.binary_fill_holes(source) & ~source)
    boxes = ndimage.find_objects(holes)
    screen["comparisons"] = {}
    for subject, path in masks.items():
        if subject == "source":
            continue
        game = read_mask(folder / path)
        if source.shape != game.shape:
            raise ValueError("Project-camera mask dimensions differ.")
        game_edge = boundary(game)
        enclosed = ndimage.binary_fill_holes(game) & ~game
        openings = []
        for number, box in enumerate(boxes, 1):
            region = holes[box] == number
            overlap = int(np.count_nonzero(region & enclosed[box]))
            visible = int(np.count_nonzero(region & ~game[box]))
            status = "preserved" if overlap else "open to exterior" if visible else "closed"
            y, x = box
            openings.append({"id": number, "bounds_xyxy": [x.start, y.start, x.stop, y.stop],
                             "source_area_px": int(region.sum()), "overlapping_opening_px": overlap,
                             "status": status})
        result = {"source_to_game_max_px": maximum_distance(edge, game_edge),
                  "game_to_source_max_px": maximum_distance(game_edge, edge),
                  "source_area_px": int(source.sum()), "game_area_px": int(game.sum()),
                  "openings": openings, "image": path.replace(".png", "-comparison.png")}
        screen["comparisons"][subject] = result
        overlay(folder / result["image"], source, game, result)


def overlay(path, source, game, result):
    pixels = np.zeros((*source.shape, 3), dtype=np.uint8)
    pixels[source & game] = (140, 140, 140)
    pixels[source & ~game] = (66, 190, 255)
    pixels[game & ~source] = (255, 154, 58)
    try:
        font = ImageFont.load_default(size=17)
    except TypeError:  # Pillow before 10.1 has a fixed-size default font.
        font = ImageFont.load_default()
    lines = ["Blue: source only    Orange: GLB only    Grey: both"]
    for opening in result["openings"]:
        lines.append(f"Opening {opening['id']}: {opening['status']}")
    if not result["openings"]:
        lines.append("No enclosed opening in the source view")
    width = max(source.shape[1], int(max(font.getlength(line) for line in lines)) + 20)
    image = Image.new("RGB", (width, source.shape[0] + 24 * len(lines) + 8))
    image.paste(Image.fromarray(pixels))
    draw = ImageDraw.Draw(image)
    for opening in result["openings"]:
        x, y, _, _ = opening["bounds_xyxy"]
        draw.text((x, y), str(opening["id"]), font=font, fill="white", stroke_width=2, stroke_fill="black")
    for i, line in enumerate(lines):
        draw.text((8, source.shape[0] + 24 * i + 3), line, font=font, fill="white")
    image.save(path)
