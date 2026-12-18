"""Turn a detailed model into a game asset and report what the reduction cost.

The source is a mesh or collection in the blend file. Without --game-mesh the tool
reduces the source to a candidate within the triangle budget (or the fewest
triangles that meet the deviation tolerance). With --plan it regenerates the game
mesh from the model's own construction plan (revolved vessel, profile sweep or profile
ledge) within the outside, inside, sweep-path and section tolerances, checks that no
attached part reaches through its host's inside surface and compares a reduction at
the same budget. It bakes the source relief into a
normal map for each requested texture size, reimports each GLB and reports
triangles, two-way deviation overall and per region, texture file sizes and a
same-camera comparison. A project camera adds pixel deviations and visible openings
at the scene's output resolution. A failed check exits with status 1 and keeps the report.
"""

import json
import math
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cli_help import ArgumentParser  # noqa: E402

SIZES = (64, 128, 256, 512, 1024, 2048, 4096)


# ---------------------------------------------------------------- inputs

def read_regions(path):
    """Validated regions: a world-space box in meters or a silhouette view direction."""
    data = json.loads(Path(path).read_text("utf-8-sig"))
    regions = data.get("regions") if isinstance(data, dict) else None
    if not isinstance(regions, list) or not regions:
        raise ValueError("The regions file needs a non-empty 'regions' list.")
    names = set()
    for region in regions:
        name = region.get("name") if isinstance(region, dict) else None
        if not isinstance(name, str) or not name.strip() or name in names:
            raise ValueError("Give each region a unique, non-empty 'name'.")
        names.add(name)
        kinds = [k for k in ("box", "silhouette") if k in region]
        if len(kinds) != 1:
            raise ValueError(f"Region '{name}': give exactly one of 'box' or 'silhouette'.")
        extra = set(region) - {"name", "tolerance", *kinds}
        if extra:
            raise ValueError(f"Region '{name}': unknown field(s) {', '.join(sorted(extra))}.")
        if "box" in region:
            box = region["box"]
            if (not isinstance(box, list) or len(box) != 2 or not all(_vector(c) for c in box)
                    or not all(a < b for a, b in zip(*box))):
                raise ValueError(f"Region '{name}': 'box' is [[min x, y, z], [max x, y, z]] in meters.")
        elif not _vector(region["silhouette"]) or not any(region["silhouette"]):
            raise ValueError(f"Region '{name}': 'silhouette' is a nonzero view direction [x, y, z].")
        if "tolerance" in region and not _positive(region["tolerance"]):
            raise ValueError(f"Region '{name}': 'tolerance' must be a positive distance in meters.")
    return regions


def _vector(value):
    return (isinstance(value, list) and len(value) == 3
            and all(isinstance(v, (int, float)) and math.isfinite(v) for v in value))


def _positive(value):
    return isinstance(value, (int, float)) and math.isfinite(value) and value > 0


# ---------------------------------------------------------------- checks

def worst(entry):
    values = [d["max_m"] for d in (entry.get("source_to_game"), entry.get("game_to_source")) if d]
    return max(values) if values else None


def checks(report):
    """Evaluate the measured report; return check rows and the failure messages."""
    rows, failures = [], []
    budget = report["target"].get("triangles")
    for size, count in report["glb_triangles"].items():
        passed = budget is None or count <= budget
        rows.append({"check": f"triangles ({size} px GLB)", "measured": count, "limit": budget,
                     "passed": passed})
        if not passed:
            failures.append(f"Triangle budget exceeded: {count} > {budget} in the {size} px GLB.")
    tolerance = report["target"].get("tolerance_m")
    overall = worst(report["deviation"])
    passed = tolerance is None or overall <= tolerance
    rows.append({"check": "deviation (overall)", "measured": overall, "limit": tolerance, "passed": passed})
    if not passed:
        failures.append(f"Overall deviation {mm(overall)} exceeds the tolerance {mm(tolerance)}.")
    for found in report.get("intrusions", []):
        failures.append(f"Part '{found['part']}' reaches through the {found['surface']} surface of "
                        f"'{found['host']}' ({found['crossings']} crossings near "
                        + ", ".join(f"{c:.3f}" for c in found["near_m"]) + " m).")
    if report.get("regeneration"):
        rows.append({"check": "attached parts stay out of cavities", "measured": len(report["intrusions"]),
                     "limit": 0, "passed": not report["intrusions"]})
    dimensions = report.get("dimensions")
    if dimensions:
        limit = report["target"].get("outside_m", tolerance)
        difference = max(abs(a - b) for a, b in zip(dimensions["source_m"], dimensions["game_m"]))
        passed = limit is None or difference <= limit
        rows.append({"check": "overall dimensions", "measured": difference, "limit": limit, "passed": passed})
        if not passed:
            failures.append(f"Overall dimensions differ by {mm(difference)}, over {mm(limit)}.")
    for region, measured in zip(report["regions"], report["deviation"]["regions"]):
        limit = region.get("tolerance", tolerance)
        value = worst(measured)
        if value is None and "surface" in region:
            passed = True  # a plan without this surface (a sweep has no inside)
        elif value is None:
            passed = False
            failures.append(f"Region '{region['name']}' contains no surface of the source or game mesh.")
        else:
            passed = limit is None or value <= limit
            if not passed:
                failures.append(f"Region '{region['name']}' deviates {mm(value)}, over its tolerance "
                                f"{mm(limit)}.")
        rows.append({"check": f"deviation in region '{region['name']}'", "measured": value,
                     "limit": limit, "passed": passed})
    return rows, failures


def mm(meters):
    return "n/a" if meters is None else f"{meters * 1000:.3f} mm"


# ---------------------------------------------------------------- images

def measure_silhouette(folder, screen):
    if "masks" in screen:
        try:
            from game_silhouette import compare_masks
        except ModuleNotFoundError as error:
            if error.name not in ("numpy", "scipy"):
                raise
            screen["unavailable"] = (
                "The project-camera masks are saved. Install NumPy and SciPy in the command-line "
                "Python to measure them on the next handoff.")
        else:
            compare_masks(folder, screen)
    return screen


def contact_sheet(folder, views):
    """One row per view and one column per subject, labelled, on a neutral background."""
    from PIL import Image, ImageChops, ImageDraw, ImageStat
    tiles = [[Image.open(folder / image["path"]).convert("RGBA") for image in row["images"]]
             for row in views]
    width, height = tiles[0][0].size
    label = 22
    sheet = Image.new("RGB", (width * len(tiles[0]), label + (height + label) * len(tiles)), (46, 46, 46))
    draw = ImageDraw.Draw(sheet)
    for column, image in enumerate(views[0]["images"]):
        draw.text((column * width + 6, 5), image["subject"], fill=(235, 235, 235))
    for r, (row, images) in enumerate(zip(views, tiles)):
        top = label + r * (height + label)
        draw.text((6, top + 4), row["view"], fill=(200, 200, 200))
        reference = images[0]
        for column, (entry, tile) in enumerate(zip(row["images"], images)):
            sheet.paste(tile, (column * width, top + label), tile)
            if column:
                # Mean RGB difference to the source inside either silhouette, 0-255.
                mask = ImageChops.lighter(reference.getchannel("A"), tile.getchannel("A"))
                mask = mask.point(lambda v: 255 if v > 8 else 0)
                diff = ImageChops.difference(reference.convert("RGB"), tile.convert("RGB")).convert("L")
                entry["difference_to_source"] = round(ImageStat.Stat(diff, mask).mean[0], 2)
    sheet.save(folder / "comparison.png")


# ---------------------------------------------------------------- report

def markdown(report, rows, failures):
    target = report["target"]
    lines = [f"# Game asset: {report['source']}", "",
             "**Result: " + ("PASSED" if not failures else "FAILED") + "**", ""]
    lines += [f"- {f}" for f in failures]
    lines += ["", f"Source: {report['source_triangles']} triangles from "
              + ", ".join(report["source_parts"]) + ".",
              "Game mesh: " + ("generated by reducing the source" if report["game_generated"]
                               else f"regenerated from the construction plan '{report['plan']}'"
                               if report.get("regeneration") else f"author-supplied '{report['game_mesh']}'")
              + f", {report['game_triangles']} triangles.",
              f"Target: budget {target.get('triangles', 'none')}, tolerance "
              + (mm(target['tolerance_m']) if target.get("tolerance_m") else "none") + ".",
              f"Normal-map ray distance: {mm(report['ray_distance_m'])}.", ""]
    if report.get("regeneration"):
        lines += regeneration_lines(report)
    lines += [
              "## Checks", "", "| Check | Measured | Limit | Result |", "| --- | --- | --- | --- |"]
    for row in rows:
        measured, limit = row["measured"], row["limit"]
        if "deviation" in row["check"] or row["check"] == "overall dimensions":
            measured, limit = mm(measured), (mm(limit) if limit is not None else "none")
        lines.append(f"| {row['check']} | {measured} | {limit if limit is not None else 'none'} | "
                     + ("pass" if row["passed"] else "**FAIL**") + " |")
    baked = bool(report["views"])
    lines += ["", "## Deviation (" + ("reimported GLB" if baked else "game mesh before export") + ")", "",
              "Source → game: how far the detailed surface lies from the game mesh (missing rounded edges, "
              "dropped parts). Game → source: how far the game mesh lies from the detailed surface "
              "(faces cutting corners, collapsed thin parts).", "",
              "| Area | Direction | Max | 95 % | Mean |", "| --- | --- | --- | --- | --- |"]
    entries = [("overall", report["deviation"])] + [
        (r["name"], r) for r in report["deviation"]["regions"]]
    for name, entry in entries:
        for key, title in (("source_to_game", "source → game"), ("game_to_source", "game → source")):
            d = entry[key]
            lines.append(f"| {name} | {title} | " + (" | ".join(mm(d[k]) for k in ("max_m", "p95_m", "mean_m"))
                                                      if d else "no samples | | ") + " |")
    if not baked:
        lines += ["", "Not baked or exported: fix the intrusion first.", ""]
        return "\n".join(lines)
    screen = report["screen_space"]
    lines += ["", "## Project-camera silhouette", ""]
    if "unavailable" in screen:
        lines.append(screen["unavailable"])
    else:
        w, h = screen["resolution_px"]
        lines += [f"Camera **{screen['camera']}**, frame {screen['frame']}, {screen['projection']}, "
                  f"{w} × {h} output pixels.", "",
                  "Maximum nearest-contour distances include the edges around openings. "
                  "An opening is preserved where an enclosed GLB opening overlaps it.", ""]
        for subject, comparison in screen["comparisons"].items():
            distances = [comparison[k] for k in ("source_to_game_max_px", "game_to_source_max_px")]
            text = (f"source → GLB {distances[0]:g} px, GLB → source {distances[1]:g} px"
                    if None not in distances else "distance unavailable (missing visible contour)")
            lines += [f"**{subject} GLB** — {text}.", ""]
            for opening in comparison["openings"]:
                lines.append(f"- Opening {opening['id']} ({opening['source_area_px']} source pixels): "
                             f"**{opening['status']}** at its source position.")
            if not comparison["openings"]:
                lines.append("No enclosed opening in the source view.")
            lines += ["", f"![Project silhouette comparison for {subject}]({comparison['image']})", ""]
    lines += ["", "## Textures", "", "| Size | albedo | normal | metal-roughness | GLB | Difference to source |",
              "| --- | --- | --- | --- | --- | --- |"]
    for size, files in report["textures"].items():
        difference = [image.get("difference_to_source") for row in report["views"]
                      for image in row["images"] if image["subject"] == f"{size} px"]
        lines.append(f"| {size} px | " + " | ".join(kb(files[k]) for k in
                                                    ("albedo.png", "normal.png", "metall-rauheit.png", "model.glb"))
                     + " | " + ", ".join(str(d) for d in difference) + " |")
    flat = [image.get("difference_to_source") for row in report["views"]
            for image in row["images"] if image["subject"] == "no normal map"]
    lines += ["", "Difference to source: mean RGB difference (0–255) per view, in the order of the views below. "
              "The same mesh without its normal map differs by " + ", ".join(str(d) for d in flat)
              + "; a smaller figure with the map shows how much relief the bake restores."]
    lines += packing_lines(report)
    lines += ["", "## Same-camera comparison", "",
              "Columns: source, each texture size, and the game mesh without its normal map. Rows: "
              + ", ".join(row["view"] for row in report["views"]) + ".", "",
              "![Source and game asset under the same cameras and light](comparison.png)", ""]
    return "\n".join(lines)


def regeneration_lines(report):
    target, regen = report["target"], report["regeneration"]
    lines = ["## Regenerated from the plan", "",
             "Tolerances: outside " + mm(target["outside_m"]) + ", inside " + mm(target["inside_m"])
             + ", sweep path " + mm(target["sweep_path_m"]) + ", section corners " + mm(target["section_m"]) + ".",
             "", "| Part | Faces | Construction |", "| --- | --- | --- |"]
    for part in regen["parts"]:
        detail = ", ".join(f"{k.removesuffix('_m').replace('_', ' ')} {mm(v) if k.endswith('_m') else v}"
                           for k, v in part.items() if k not in ("part", "faces"))
        lines.append(f"| {part['part']} | {part['faces']} | {detail} |")
    lines.append("")
    if report["intrusions"]:
        lines += [f"Intrusion: '{f['part']}' crosses the {f['surface']} surface of '{f['host']}'." for f in
                  report["intrusions"]] + [""]
    else:
        lines += ["No attached part reaches through the surface of its host it must stay behind.", ""]
    reduced = report.get("reduction_at_budget")
    if reduced:
        lines += ["Reducing the detailed model to the same budget instead "
                  f"({reduced['triangles']} triangles, measured before export):", "",
                  "| Area | Regenerated | Reduced |", "| --- | --- | --- |"]
        ours = report["prepared_deviation"]
        pairs = [("overall", ours, reduced["deviation"])] + [
            (a["name"], a, b) for a, b in zip(ours["regions"], reduced["deviation"]["regions"])]
        for name, a, b in pairs:
            lines.append(f"| {name} | {mm(worst(a))} | {mm(worst(b))} |")
        lines.append("")
    return lines


def uv_packing(asset_file):
    """Packing mode, island shape, time and occupied atlas fraction from a bake report."""
    atlas = json.loads(asset_file.read_text("utf-8"))["uv_atlas"]
    return {"layout": atlas["selected"], **atlas["packing"]}


def packing_lines(report):
    packing = report.get("uv_packing")
    if not packing:
        return []
    lines = ["", "## UV atlas", "", "| Size | Packing | Island shape | Packing time | Occupied | Layout |",
             "| --- | --- | --- | --- | --- | --- |"]
    for size, p in packing.items():
        shape = p["shape"] + (" (fallback)" if p["fallback"] else "")
        lines.append(f"| {size} px | {p['requested']} | {shape} | {p['seconds']:.2f} s | "
                     f"{p['occupied_fraction']:.1%} | {p['layout'].replace('_', ' ')} |")
    lines += ["", "Fast packing places island bounding boxes; `--packing tight` places convex hulls, which can "
              "fill the atlas more fully but takes far longer on dense meshes."]
    return lines


def kb(size):
    return f"{size / 1024:.1f} KiB"


# ---------------------------------------------------------------- main

def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("blend", type=Path, help="Project blend file containing the detailed source.")
    parser.add_argument("source", help="Source mesh or collection name (all rendered surfaces are joined).")
    parser.add_argument("output", type=Path, help="New output folder.")
    parser.add_argument("--triangles", type=int, help="Triangle budget of the game mesh.")
    parser.add_argument("--tolerance", type=float, help="Allowed deviation in meters, in both directions.")
    parser.add_argument("--game-mesh", help="Use this author-made mesh instead of reducing the source.")
    parser.add_argument("--plan", type=Path,
                        help="Regenerate the game mesh from this construction plan "
                             "(revolved vessel, profile sweep or profile ledge).")
    parser.add_argument("--outside", type=float,
                        help="With --plan: deviation allowed on outside surfaces in meters (default --tolerance).")
    parser.add_argument("--inside", type=float,
                        help="With --plan: deviation allowed on rarely seen inside surfaces (default 4 x outside).")
    parser.add_argument("--sweep-path", type=float,
                        help="With --plan: deviation of resampled sweep paths (default half the outside).")
    parser.add_argument("--section", type=float,
                        help="With --plan: deviation of swept section corners (default half the outside).")
    parser.add_argument("--lead-in", type=float,
                        help="With --plan: length kept in the planned direction at each attachment end "
                             "(default: the section's width).")
    parser.add_argument("--regions", type=Path,
                        help="JSON file with regions that matter most, each with an optional own tolerance.")
    parser.add_argument("--size", type=int, choices=SIZES, action="append",
                        help="Texture size; repeat for several sizes from one bake setup (default 512).")
    parser.add_argument("--pixels-per-meter", type=float, help="Required atlas texel density.")
    parser.add_argument("--packing", choices=("fast", "tight"), default="fast",
                        help="UV island packing: fast bounding boxes (default) or slower, tighter convex hulls.")
    parser.add_argument("--ray-distance", type=float,
                        help="Normal-map projection length in meters (default: three times the measured deviation).")
    a = parser.parse_args()
    plan_flags = ("outside", "inside", "sweep_path", "section", "lead_in")
    if a.plan is None:
        if a.triangles is None and a.tolerance is None:
            parser.error("Give a game target: --triangles, --tolerance or both.")
        for name in plan_flags:
            if getattr(a, name) is not None:
                parser.error(f"--{name.replace('_', '-')} needs --plan.")
    else:
        if a.game_mesh is not None:
            parser.error("Give either --game-mesh or --plan.")
        if a.outside is None:
            a.outside = a.tolerance
        if a.outside is None:
            parser.error("With --plan, give the outside tolerance: --outside or --tolerance.")
        if a.inside is None:
            a.inside = 4 * a.outside
        for name in ("sweep_path", "section"):
            if getattr(a, name) is None:
                setattr(a, name, a.outside / 2)
    if a.triangles is not None and a.triangles < 12:
        parser.error("--triangles must be at least 12.")
    for name in ("tolerance", "ray_distance", "pixels_per_meter", *plan_flags):
        value = getattr(a, name)
        if value is not None and not _positive(value):
            parser.error(f"--{name.replace('_', '-')} must be a finite positive number.")
    regions = read_regions(a.regions) if a.regions else []
    if a.plan is not None:
        plan = a.plan.resolve(strict=True)
        for name in ("outside surface", "inside surface"):
            if any(r["name"] == name for r in regions):
                parser.error(f"The region name '{name}' is reserved for --plan.")
        regions += [{"name": "outside surface", "surface": "outside", "tolerance": a.outside},
                    {"name": "inside surface", "surface": "inside", "tolerance": a.inside}]
    sizes = sorted(set(a.size or [512]))

    from studio import new_path, run_blender
    dest = new_path(a.output)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="game-asset-") as tmp:
        stage = Path(tmp) / "asset"
        stage.mkdir()
        region_file = stage / "regions.json"
        region_file.write_text(json.dumps({"regions": regions}, indent=2), "utf-8")
        setup, measure = stage / "setup.blend", stage / "prepare.json"
        args = ["prepare", setup, measure, "--source", a.source, "--regions", region_file]
        flags = [("--game-mesh", a.game_mesh), ("--triangles", a.triangles),
                 ("--tolerance", a.tolerance), ("--ray-distance", a.ray_distance)]
        if a.plan is not None:
            flags += [("--plan", plan)] + [("--" + name.replace("_", "-"), getattr(a, name)) for name in plan_flags]
        for flag, value in flags:
            if value is not None:
                args += [flag, value]
        run_blender("game_asset_blender.py", args, a.blend)
        prepared = json.loads(measure.read_text("utf-8"))
        ray = prepared["ray_distance"]
        # A part reaching into its host's cavity makes the mesh unusable; report it unbaked.
        baked = not prepared["intrusions"]
        for size in sizes if baked else ():
            bake = [setup, prepared["game_object"], stage / str(size), "--size", size,
                    "--detail-source", prepared["source_object"], "--ray-distance", ray, "--packing", a.packing]
            if a.pixels_per_meter is not None:
                bake += ["--pixels-per-meter", a.pixels_per_meter]
            run_blender("bake_asset.py", bake, setup)
        compared = stage / "compare.json"
        if baked:
            run_blender("game_asset_blender.py", ["compare", stage, measure, compared, "--sizes", *sizes,
                                                  "--regions", region_file], setup)
            result = json.loads(compared.read_text("utf-8"))
        else:
            result = {"glb_triangles": {}, "deviation": prepared["deviation"], "dimensions": None, "views": []}
            sizes = []
        report = {
            "source": a.source,
            "source_parts": prepared["source_parts"],
            "source_triangles": prepared["source_triangles"],
            "game_generated": prepared["game_generated"],
            "game_mesh": a.game_mesh,
            "game_triangles": prepared["game_triangles"],
            "target": {k: v for k, v in (("triangles", a.triangles), ("tolerance_m", a.tolerance),
                                         *(((name + "_m", getattr(a, name)) for name in plan_flags
                                            if a.plan is not None))) if v},
            "plan": a.plan and a.plan.name,
            "regeneration": prepared["regeneration"],
            "intrusions": prepared["intrusions"],
            "reduction_at_budget": prepared["reduction_at_budget"],
            "prepared_deviation": prepared["deviation"],
            "dimensions": result["dimensions"],
            "regions": regions,
            "ray_distance_m": ray * prepared["scale_length"],
            "reduction_search": prepared["search"],
            "glb_triangles": result["glb_triangles"],
            "deviation": result["deviation"],
            "textures": {str(size): {f.name: f.stat().st_size for f in sorted((stage / str(size)).iterdir())
                                     if f.suffix in (".png", ".glb")} for size in sizes},
            "views": result["views"],
            "uv_packing": {str(size): uv_packing(stage / str(size) / "asset.json") for size in sizes},
        }
        if baked:
            contact_sheet(stage, report["views"])
            report["screen_space"] = measure_silhouette(stage, result["screen_space"])
        rows, failures = checks(report)
        report.update(checks=rows, failures=failures, passed=not failures)
        (stage / "report.json").write_text(json.dumps(report, indent=2), "utf-8")
        (stage / "report.md").write_text(markdown(report, rows, failures), "utf-8")
        for name in (measure, compared):
            name.unlink(missing_ok=True)
        shutil.move(str(stage), str(dest))
    print(f"Report: {dest / 'report.md'}")
    for size in sizes:
        print(f"GLB {size} px: {dest / str(size) / 'model.glb'} ({result['glb_triangles'][str(size)]} triangles)")
    if failures:
        sys.exit("Game asset check failed:\n" + "\n".join("- " + f for f in failures))


if __name__ == "__main__":
    main()
