"""Build a Blender model from overlapping photos with photogrammetry software that is already installed.

detect names the supported software it finds. build places the photos, checks their
coverage, reconstructs a textured mesh and saves it with the photo cameras. finish
sets the scale from a known distance or crops the surroundings without repeating the
reconstruction. The tool never installs or downloads anything. A failed coverage check
exits with status 1 and keeps the report.
"""
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import time

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from cli_help import ArgumentParser
from studio import digest, new_path, run_blender

PHOTOS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
UNREADABLE = {".heic", ".heif", ".dng", ".cr2", ".cr3", ".nef", ".arw"}
OPENMVS = ("InterfaceCOLMAP", "DensifyPointCloud", "ReconstructMesh", "TextureMesh")
MIN_PHOTOS = 8
MIN_SHARE = 0.8
# One ring of photos leaves the top and undercuts unseen and places less reliably.
MIN_HEIGHT_SPREAD = 12
# Degrees without a photo around the subject: a wall, a relief or terrain.
ONE_SIDED = 120
# Photographers keep the horizon roughly level, so many tilted photos reveal a false placement.
MAX_TILT = 12
FALLBACK = ("Without photogrammetry software, model from the photos instead: "
            "references/model-planning.md#multi-view-references")
CAPTURE_ADVICE = (
    "Take 24 or more sharp photos that overlap by at least two thirds.",
    "Walk around the subject at two or three camera heights, about 15 to 20 degrees apart.",
    "Keep the subject, the light and the zoom unchanged. Move the camera, not the subject.",
    "Give plain or glossy surfaces visible texture, for example a patterned base or matte spray.",
    "Connect close-ups to the overview with photos taken at distances in between.",
)


# ---------------------------------------------------------------- installed software

def executable(variable, names, folders=()):
    """The program from its environment variable, PATH or a known installation folder."""
    explicit = os.environ.get(variable)
    if explicit:
        path = Path(explicit)
        for candidate in [path, *(path / name for name in names)]:
            if candidate.is_file():
                return candidate.resolve()
        raise ValueError(f"{variable} does not point to an existing program: {explicit}")
    for name in names:
        found = shutil.which(name)
        if found:
            return Path(found).resolve()
    for folder in folders:
        for name in names:
            if (Path(folder) / name).is_file():
                return (Path(folder) / name).resolve()
    return None


def registered_folders(title):
    """Installation folders that Windows lists for a program, newest version first."""
    if sys.platform != "win32":
        return []
    import winreg
    found = []
    for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        for view in (winreg.KEY_WOW64_64KEY, winreg.KEY_WOW64_32KEY):
            try:
                parent = winreg.OpenKey(root, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                                        0, winreg.KEY_READ | view)
            except OSError:
                continue
            with parent:
                for index in range(winreg.QueryInfoKey(parent)[0]):
                    try:
                        with winreg.OpenKey(parent, winreg.EnumKey(parent, index)) as key:
                            name = str(winreg.QueryValueEx(key, "DisplayName")[0])
                            folder = winreg.QueryValueEx(key, "InstallLocation")[0]
                    except OSError:
                        continue
                    if folder and title.lower() in name.lower():
                        version = [int(n) for n in "".join(c if c.isdigit() else " " for c in name).split()]
                        found.append((version, folder))
    return [folder for _, folder in sorted(found, reverse=True)]


def detect():
    """Each supported route with its programs and what is missing."""
    windows = sys.platform == "win32"
    exe = ".exe" if windows else ""
    reality = executable("LOKALSTUDIO_REALITYSCAN", ["RealityScan.exe"],
                         registered_folders("RealityScan")) if windows else None
    programs = Path(os.environ.get("ProgramFiles", "C:/Program Files"))
    colmap = executable("LOKALSTUDIO_COLMAP", ["colmap" + exe, "bin/colmap" + exe],
                        [programs / "COLMAP"] if windows else [])
    folders = [programs / "OpenMVS"] if windows else [
        "/usr/local/bin/OpenMVS", "/usr/bin/OpenMVS", "/opt/homebrew/bin/OpenMVS"]
    mvs = {name: executable("LOKALSTUDIO_OPENMVS", [name + exe], folders) for name in OPENMVS}
    missing = ([] if colmap else ["COLMAP"]) + ([] if all(mvs.values()) else ["OpenMVS"])
    return {"realityscan": {"ready": bool(reality), "programs": {"RealityScan": reality},
                            "missing": [] if reality else ["RealityScan"]},
            "colmap": {"ready": not missing, "programs": {"COLMAP": colmap, **mvs}, "missing": missing}}


def choose(found, wanted):
    if wanted != "auto":
        if not found[wanted]["ready"]:
            raise ValueError(f"Not found: {', '.join(found[wanted]['missing'])}. {FALLBACK}")
        return wanted
    for name, route in found.items():
        if route["ready"]:
            return name
    raise ValueError("No supported photogrammetry software found (RealityScan, or COLMAP with OpenMVS). "
                     "Nothing was installed. " + FALLBACK)


# ---------------------------------------------------------------- photos and cameras

def stage_photos(folder, dest):
    """Upright copies, because the reconstruction programs write beside their input."""
    files = sorted(p for p in Path(folder).resolve(strict=True).iterdir() if p.is_file())
    skipped = [p.name for p in files if p.suffix.lower() in UNREADABLE]
    if skipped:
        raise ValueError(f"Convert these photos to JPEG or PNG first: {', '.join(skipped[:5])}")
    sources = [p for p in files if p.suffix.lower() in PHOTOS]
    if len(sources) < 3:
        raise ValueError(f"Found {len(sources)} photos in {folder}. A reconstruction needs an overlapping series.")
    if len({p.stem.lower() for p in sources}) != len(sources):
        raise ValueError("Two photos share a name. Give each photo its own name.")
    dest.mkdir()
    rows, lenses = [], set()
    for path in sources:
        with Image.open(path) as image:
            exif = image.getexif()
            size, turned = image.size, exif.get(0x0112, 1) != 1
            focal = exif.get_ifd(0x8769).get(0x920A)
            if turned:
                upright = ImageOps.exif_transpose(image)
                size = upright.size
                quality = {"quality": 97, "subsampling": 0} if path.suffix.lower() in (".jpg", ".jpeg") else {}
                upright.save(dest / path.name, exif=upright.getexif().tobytes(), **quality)
        if not turned:
            shutil.copyfile(path, dest / path.name)
        lenses.add((size, str(focal), str(exif.get(0x0110))))
        rows.append({"file": path.name, "sha256": digest(path)})
    return rows, len(lenses) == 1


def quaternion_matrix(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def read_cameras(folder):
    """Pinhole cameras and a sample of scene points from a COLMAP text model."""
    def rows(name):
        with (Path(folder) / name).open(encoding="utf-8") as source:
            for line in source:
                if not line.startswith("#"):
                    yield line.rstrip("\n")
    lenses = {}
    for line in rows("cameras.txt"):
        if line.strip():
            number, model, width, height, *values = line.split()
            values = [float(v) for v in values]
            if model == "SIMPLE_PINHOLE":
                values.insert(0, values[0])
            elif model != "PINHOLE":
                raise ValueError(f"Expected undistorted pinhole cameras, found {model}.")
            lenses[number] = {"size": [int(width), int(height)], "focal": values[:2], "center": values[2:4]}
    cameras, images = [], rows("images.txt")
    for line in images:
        if not line.strip():
            continue
        next(images, None)  # matched image points
        fields = line.split(maxsplit=9)
        rotation = quaternion_matrix([float(v) for v in fields[1:5]])
        shift = np.array([float(v) for v in fields[5:8]])
        cameras.append({"photo": fields[9], **lenses[fields[8]], "rotation": rotation.tolist(),
                        "position": (-rotation.T @ shift).tolist()})
    points = [[float(v) for v in line.split(maxsplit=4)[1:4]] for line in rows("points3D.txt") if line.strip()]
    return sorted(cameras, key=lambda c: c["photo"]), np.array(points[::len(points) // 20000 + 1], float).reshape(-1, 3)


def up_direction(cameras):
    """Photographers tilt the camera up and down, but mostly keep its horizontal edge level."""
    turns = np.array([c["rotation"] for c in cameras])
    mean_up = -turns[:, 1].mean(axis=0)
    values, vectors = np.linalg.eigh(turns[:, 0].T @ turns[:, 0] / len(turns))
    up = vectors[:, 0] if values[1] > 0.03 else mean_up
    if up @ mean_up < 0:
        up = -up
    return up / np.linalg.norm(up)


def subject_point(cameras, points):
    """Where the viewing directions meet, or the middle of the scene points for parallel views."""
    centers = np.array([c["position"] for c in cameras])
    axes = np.array([c["rotation"] for c in cameras])[:, 2]
    blocks = np.eye(3) - axes[:, :, None] * axes[:, None, :]
    system = blocks.sum(axis=0)
    if np.linalg.eigvalsh(system)[0] / len(cameras) > 0.05:
        target = np.linalg.solve(system, np.einsum("nij,nj->i", blocks, centers))
        if np.mean(np.einsum("ij,ij->i", target - centers, axes) > 0) > 0.9:
            return target
    return np.median(points, axis=0) if len(points) else (centers + axes).mean(axis=0)


def coverage(total, cameras, points):
    """Measure how the placed photos surround the subject, with reasons to stop or to take care."""
    result = {"photos": total, "placed": len(cameras)}
    stop, notes = [], []
    if len(cameras) < MIN_PHOTOS:
        stop.append(f"Only {len(cameras)} photos could be placed; at least {MIN_PHOTOS} are needed.")
    if len(cameras) < MIN_SHARE * total:
        stop.append(f"Only {len(cameras)} of {total} photos could be placed. The others lack overlap or sharp detail.")
    if len(cameras) >= 3:
        up = up_direction(cameras)
        rays = np.array([c["position"] for c in cameras]) - subject_point(cameras, points)
        rays /= np.linalg.norm(rays, axis=1)[:, None]
        height = np.degrees(np.arcsin(np.clip(rays @ up, -1, 1)))
        side = np.linalg.svd(up[None])[2][1:]
        turn = np.sort(np.degrees(np.arctan2(rays @ side[1], rays @ side[0])))
        gap = float(np.diff(np.r_[turn, turn[0] + 360]).max())
        spread = float(np.percentile(height, 90) - np.percentile(height, 10))
        result.update(largest_gap_deg=round(gap, 1), height_spread_deg=round(spread, 1))
        if gap < ONE_SIDED and spread < MIN_HEIGHT_SPREAD:
            stop.append(f"All photos around the subject share one camera height (spread {spread:.0f} degrees).")
        tilt = np.degrees(np.arcsin(np.clip(np.abs(np.array([c["rotation"] for c in cameras])[:, 0] @ up), 0, 1)))
        tilted = [c["photo"] for c, angle in zip(cameras, tilt) if angle > MAX_TILT]
        if len(tilted) > 0.2 * len(cameras):
            stop.append(f"{len(tilted)} of {len(cameras)} photos have no common horizon, so their placement is probably "
                        "wrong. Placement can differ between runs: repeat the build once or try the other software.")
        elif tilted:
            notes.append(f"Tilted against the other photos: {', '.join(tilted)}. Check that they are placed correctly.")
        if gap >= ONE_SIDED:
            notes.append(f"No photo looks from a {gap:.0f} degree sector. Surfaces facing it are missing or guessed.")
        elif gap > 45:
            notes.append(f"The largest step between viewing directions is {gap:.0f} degrees. Check that side closely.")
    return {**result, "stop": stop, "notes": notes}


# ---------------------------------------------------------------- scale

def triangulate(views):
    """Closest point to the viewing rays and its largest pixel error."""
    blocks, right, rays = np.zeros((3, 3)), np.zeros(3), []
    for camera, pixel in views:
        turn, position = np.array(camera["rotation"]), np.array(camera["position"])
        ray = turn.T @ np.append((np.asarray(pixel, float) - camera["center"]) / camera["focal"], 1)
        ray /= np.linalg.norm(ray)
        block = np.eye(3) - np.outer(ray, ray)
        blocks += block
        right += block @ position
        rays.append(ray)
    angle = math.degrees(math.acos(float(np.clip((np.array(rays) @ np.array(rays).T).min(), -1, 1))))
    if angle < 3:
        raise ValueError(f"The marked photos look from nearly the same direction ({angle:.1f} degrees). "
                         "Mark the point in photos from clearly different positions.")
    point = np.linalg.solve(blocks, right)
    error = 0
    for camera, pixel in views:
        seen = np.array(camera["rotation"]) @ (point - camera["position"])
        if seen[2] <= 0:
            raise ValueError("A marked point lies behind its camera. Check the marks.")
        shown = seen[:2] / seen[2] * camera["focal"] + camera["center"]
        error = max(error, float(np.linalg.norm(shown - pixel)))
    return point, error


def measure_scale(path, cameras):
    """Meters per reconstruction unit from known distances between points marked in the photos."""
    data = json.loads(Path(path).read_text("utf-8-sig"))
    entries = data.get("distances") if isinstance(data, dict) else None
    if not isinstance(entries, list) or not entries:
        raise ValueError("The scale file needs a non-empty 'distances' list.")
    by_name = {c["photo"]: c for c in cameras}
    rows = []
    for entry in entries:
        meters = entry.get("meters")
        if isinstance(meters, bool) or not isinstance(meters, (int, float)) or not 0 < meters < math.inf:
            raise ValueError("Give each distance a positive length in 'meters'.")
        ends, errors = [], []
        for end in ("from", "to"):
            marks = entry.get(end)
            if not isinstance(marks, dict) or len(marks) < 2:
                raise ValueError(f"Mark '{end}' in at least two photos as {{\"photo.jpg\": [x, y]}}.")
            views = []
            for photo, pixel in marks.items():
                if photo not in by_name:
                    raise ValueError(f"'{photo}' is not one of the placed photos in scan/photos.")
                size = by_name[photo]["size"]
                if len(pixel) != 2 or not all(0 <= v <= s for v, s in zip(pixel, size)):
                    raise ValueError(f"The mark in '{photo}' lies outside its {size[0]} x {size[1]} pixels.")
                views.append((by_name[photo], pixel))
            point, error = triangulate(views)
            limit = max(3, 0.004 * max(max(camera["size"]) for camera, _ in views))
            if error > limit:
                raise ValueError(f"The marks for '{end}' miss each other by {error:.1f} pixels (limit {limit:.0f}). "
                                 "Mark exactly the same point in each photo.")
            ends.append(point)
            errors.append(error)
        rows.append({"name": entry.get("name", f"distance {len(rows) + 1}"), "meters": meters,
                     "units": float(np.linalg.norm(ends[1] - ends[0])), "mark_error_px": round(max(errors), 2)})
    units, meters = (np.array([r[key] for r in rows]) for key in ("units", "meters"))
    if units.min() <= 0:
        raise ValueError("The two ends of a distance coincide.")
    scale = float(units @ meters / (units @ units))
    for row in rows:
        row["deviation_percent"] = round(100 * (scale * row["units"] / row["meters"] - 1), 2)
    return scale, rows


# ---------------------------------------------------------------- reconstruction

class Runner:
    """Run external steps with a log file each and show the end of the log of a failed step."""

    def __init__(self, folder):
        self.folder, self.steps = folder, []

    def __call__(self, name, command, cwd=None):
        print(f"{name} ...", flush=True)
        log, start = self.folder / f"{len(self.steps) + 1:02}-{name}.log", time.monotonic()
        with log.open("wb") as out:
            code = subprocess.run([str(c) for c in command], cwd=cwd, stdin=subprocess.DEVNULL,
                                  stdout=out, stderr=subprocess.STDOUT).returncode
        self.steps.append({"step": name, "seconds": round(time.monotonic() - start, 1)})
        if code:
            tail = log.read_text("utf-8", errors="replace").strip().splitlines()[-12:]
            raise ValueError(f"{name} failed with exit code {code}:\n" + "\n".join(tail))


class RealityScan:
    # The COLMAP export writes undistorted photos with their cameras. Naming 5 keeps the file names.
    EXPORT = """<Configuration id="{2D5793BC-A65D-4318-A1B9-A05044608385}">
  <entry key="calexFileFormatId" value="{280B11A4-F9A3-47D1-AE58-C0DEA33487D8}"/>
  <entry key="calexFileFormat" value="COLMAP"/>
  <entry key="calexExportUndistorted" value="true"/>
  <entry key="calexExportImages" value="true"/>
  <entry key="calexUndistPrincipal" value="true"/>
  <entry key="calexUndistMaxPixels" value="0"/>
  <entry key="calexUndistortNaming" value="5"/>
  <entry key="calexUndistortImageFormat" value="jpg"/>
</Configuration>
"""
    # Model axes (Z up) to the axes of the exported cameras (Y down).
    MESH_AXES = [[1, 0, 0], [0, 0, -1], [0, 1, 0]]

    def __init__(self, programs, work, run, options):
        self.work, self.run, self.options = work, run, options
        self.start = [programs["RealityScan"], "-headless", "-stdConsole", "-silent", work,
                      "-set", "appQuitOnError=true"]

    def align(self, photos, one_lens):
        settings, target = self.work / "cameras.xml", self.work / "cameras"
        settings.write_text(self.EXPORT, "utf-8")
        target.mkdir()
        # One lens for the whole series keeps its focal length from drifting per photo.
        lens = ["-selectAllImages", "-setConstantCalibrationGroups"] if one_lens else []
        self.run("align", [*self.start, "-addFolder", photos, *lens, "-align", "-selectMaximalComponent",
                           "-exportRegistration", target / "scan.txt", settings,
                           "-save", self.work / "scan.rsproj", "-quit"])
        return target / "sparse/0", target / "images"

    def mesh(self, surrounded):
        obj = self.work / "mesh/model.obj"
        obj.parent.mkdir()
        # Marginal triangles close the volume: a plausible base under a subject, an invented skin around terrain.
        closing = ["-cleanModel"] if surrounded else ["-selectMarginalTriangles", "-removeSelectedTriangles"]
        self.run("mesh", [*self.start, "-load", self.work / "scan.rsproj", "-selectMaximalComponent",
                          "-setReconstructionRegionAuto", "-calculateNormalModel", *closing,
                          "-simplify", self.options.triangles, "-calculateTexture",
                          "-exportSelectedModel", obj, "-quit"])
        return obj


class Colmap:
    MESH_AXES = [[1, 0, 0], [0, 1, 0], [0, 0, 1]]

    def __init__(self, programs, work, run, options):
        self.programs, self.work, self.run, self.options = programs, work, run, options

    def help(self, *command):
        shown = subprocess.run([str(self.programs["COLMAP"]), *command], capture_output=True, text=True,
                               errors="replace", stdin=subprocess.DEVNULL)
        return shown.stdout + shown.stderr

    def colmap(self, step, *arguments):
        self.run(step, [self.programs["COLMAP"], step, *arguments])

    def graphics(self, step, newer, older):
        """The option name depends on the version. Builds without CUDA would need a display for it."""
        group = newer if f"--{newer}.use_gpu" in self.help(step, "-h") else older
        return f"--{group}.use_gpu", int("with CUDA" in self.help("help"))

    def align(self, photos, one_lens):
        database, sparse = self.work / "features.db", self.work / "sparse"
        sparse.mkdir()
        self.colmap("feature_extractor", "--database_path", database, "--image_path", photos,
                    "--ImageReader.single_camera", int(one_lens), "--ImageReader.camera_model", "SIMPLE_RADIAL",
                    *self.graphics("feature_extractor", "FeatureExtraction", "SiftExtraction"))
        self.colmap("exhaustive_matcher", "--database_path", database,
                    *self.graphics("exhaustive_matcher", "FeatureMatching", "SiftMatching"))
        try:
            self.colmap("mapper", "--database_path", database, "--image_path", photos, "--output_path", sparse)
        except ValueError:  # the mapper also fails when no two photos match
            if not list(sparse.glob("*/images.bin")):
                return None, None
            raise
        models = []
        for path in sparse.glob("*/images.bin"):
            with path.open("rb") as source:
                models.append((struct.unpack("<Q", source.read(8))[0], path.parent))
        if not models:
            return None, None
        self.dense = self.work / "dense"
        self.colmap("image_undistorter", "--image_path", photos, "--input_path", max(models)[1],
                    "--output_path", self.dense, "--max_image_size", self.options.image_size)
        self.colmap("model_converter", "--input_path", self.dense / "sparse",
                    "--output_path", self.dense / "sparse", "--output_type", "TXT")
        return self.dense / "sparse", self.dense / "images"

    def mesh(self, surrounded):
        folder = self.work / "mesh"
        folder.mkdir()
        # The automatic region fits a subject seen from all sides and cuts walls and terrain short.
        region = () if surrounded else ("--estimate-roi", 0, "--crop-to-roi", 0)
        steps = (
            ("InterfaceCOLMAP", "-i", self.dense, "-o", folder / "scene.mvs", "--image-folder", self.dense / "images"),
            ("DensifyPointCloud", "-i", folder / "scene.mvs", "-o", folder / "dense.mvs", *region),
            ("ReconstructMesh", "-i", folder / "dense.mvs", "-o", folder / "surface.ply",
             "--target-face-num", self.options.triangles, *region[2:]),
            # Seam leveling in OpenMVS 2.4 paints patches black. The empty color is a neutral gray.
            ("TextureMesh", "-i", folder / "dense.mvs", "-m", folder / "surface.ply", "-o", folder / "model.obj",
             "--export-type", "obj", "--global-seam-leveling", 0, "--local-seam-leveling", 0,
             "--sharpness-weight", 0, "--empty-color", 0x808080))
        for name, *arguments in steps:
            self.run(name, [self.programs[name], *arguments, "-w", folder], cwd=folder)
        return folder / "model.obj"


ROUTES = {"realityscan": RealityScan, "colmap": Colmap}


# ---------------------------------------------------------------- report

def contact_sheet(stage, scan, views):
    """Photo, textured model and plain surface from the same camera in each row."""
    rows = []
    for number, view in enumerate(views, 1):
        row = [Image.open(stage / "views" / view[key]).convert("RGB") for key in ("textured", "plain")]
        with Image.open(scan / "photos" / view["camera"]) as photo:
            row.insert(0, photo.convert("RGB").resize(row[0].size, Image.LANCZOS))
        view["photo"] = f"{number}-photo.png"
        row[0].save(stage / "views" / view["photo"])
        rows.append(row)
    width = max(i.width for row in rows for i in row)
    heights = [max(i.height for i in row) + 24 for row in rows]
    sheet = Image.new("RGB", (3 * width, sum(heights)), "#202020")
    draw, top = ImageDraw.Draw(sheet), 0
    for row, view, height in zip(rows, views, heights):
        for column, (image, label) in enumerate(zip(row, (view["camera"], "model with photo texture", "surface only"))):
            draw.text((column * width + 6, top + 6), label, fill="white")
            sheet.paste(image, (column * width, top + 24))
        top += height
    sheet.save(stage / "comparison.png")


def markdown(report):
    seen, model = report["coverage"], report.get("model")
    lines = ["# Model from a photo series", "", f"**Result: {report['result']}**", "",
             f"- Software: {report['software']}",
             f"- Photos placed: {seen['placed']} of {seen['photos']}"]
    if report["unplaced"]:
        lines.append(f"- Not placed: {', '.join(report['unplaced'])}")
    if "largest_gap_deg" in seen:
        lines.append(f"- Viewing directions: largest gap {seen['largest_gap_deg']} degrees, camera heights spread "
                     f"over {seen['height_spread_deg']} degrees")
    lines += [f"- {'Accepted despite' if model else 'Stopped'}: {text}" for text in seen["stop"]]
    lines += [f"- Note: {text}" for text in seen["notes"]]
    if not model:
        return "\n".join([*lines, "", "## Capture advice", "", *(f"- {text}" for text in CAPTURE_ADVICE), ""])
    scale = report["scale"]
    if scale["known"]:
        lines.append("- Scale: set from known distances")
        for row in scale["distances"]:
            lines.append(f"  - {row['name']}: {row['meters']:.4g} m, deviation {row['deviation_percent']} %, "
                         f"marks within {row['mark_error_px']} px")
        if len(scale["distances"]) == 1:
            lines.append("  - One distance sets the scale. Add a second one to check it.")
    else:
        lines.append("- Scale: **unknown**. The longest side is set to 1 unit. Do not read sizes from this model.")
    unit = "m" if scale["known"] else "units"
    lines += [f"- Size: {' x '.join(f'{v:.4g}' for v in model['size'])} {unit}",
              f"- Mesh: {model['triangles']} triangles, {model['open_edges']} open edges, "
              f"{model['removed_triangles']} cropped, loose or degenerate triangles removed", "",
              "Each row shows the photo, the textured model and the bare surface from the same camera. The texture "
              "comes from these photos, so it looks right even where the surface is wrong. Judge shape in the last column.",
              "", "![Photo, textured model and surface](comparison.png)", ""]
    return "\n".join(lines)


def write_report(stage, report):
    (stage / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), "utf-8")
    (stage / "report.md").write_text(markdown(report), "utf-8")


def finish(stage, scan, report, scale_file=None, crop=None):
    """Scale, level, crop and clean the mesh in Blender and compare it with the photos."""
    data = json.loads((scan / "scan.json").read_text("utf-8"))
    if scale_file:
        scale, rows = measure_scale(scale_file, data["cameras"])
        report["scale"] = {"known": True, "meters_per_unit": scale, "distances": rows}
    report.setdefault("scale", {"known": False, "meters_per_unit": None, "distances": []})
    report.setdefault("crops", [])
    if crop:
        report["crops"] = [*report["crops"], {"box": crop, "frame": report["model"]["transform"]}]
    job = {"scan": str(scan), **data, "up": up_direction(data["cameras"]).tolist(),
           "scale": report["scale"]["meters_per_unit"], "crops": report["crops"]}
    (stage / "views").mkdir()
    (stage / "job.json").write_text(json.dumps(job), "utf-8")
    run_blender("photo_series_blender.py", [stage / "job.json", stage])
    report.update(model=json.loads((stage / "model.json").read_text("utf-8")), result="model built")
    for name in ("job.json", "model.json"):
        (stage / name).unlink()
    contact_sheet(stage, scan, report["model"]["views"])
    write_report(stage, report)


def build(args):
    found = detect()
    name = choose(found, args.software)
    programs = found[name]["programs"]
    dest = new_path(args.output)
    print("Using " + ", ".join(f"{k} ({v})" for k, v in programs.items()))
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="photo-series-") as tmp:
        work, stage = Path(tmp) / "work", Path(tmp) / "result"
        work.mkdir()
        stage.mkdir()
        run = Runner(work)
        photos, one_lens = stage_photos(args.photos, work / "photos")
        route = ROUTES[name](programs, work, run, args)
        model, undistorted = route.align(work / "photos", one_lens)
        cameras, points = read_cameras(model) if model else ([], np.empty((0, 3)))
        placed = {Path(c["photo"]).stem for c in cameras}
        seen = coverage(len(photos), cameras, points)
        report = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "software": name,
                  "programs": {k: str(v) for k, v in programs.items()}, "photos": photos,
                  "unplaced": [p["file"] for p in photos if Path(p["file"]).stem not in placed],
                  "coverage": seen, "steps": run.steps}
        print(f"Placed {seen['placed']} of {seen['photos']} photos.")
        if len(cameras) < 3 or seen["stop"] and not args.accept_coverage:
            report["result"] = "stopped, coverage too low"
            write_report(stage, report)
            shutil.move(str(stage), str(dest))
            sys.exit("\n- ".join(["Coverage is too low for a reliable model:", *seen["stop"]])
                     + "\n" + "\n- ".join(["Capture advice:", *CAPTURE_ADVICE])
                     + f"\nReport: {dest / 'report.md'}")
        mesh = route.mesh(seen["largest_gap_deg"] < ONE_SIDED)
        if not mesh.is_file():
            raise ValueError("The software finished without writing a mesh.")
        scan = stage / "scan"
        (scan / "mesh").mkdir(parents=True)
        shutil.move(str(undistorted), str(scan / "photos"))
        for path in list(mesh.parent.iterdir()):
            if path.suffix.lower() in (".obj", ".mtl", *PHOTOS):
                shutil.move(str(path), str(scan / "mesh" / path.name))
        (scan / "scan.json").write_text(json.dumps(
            {"mesh": f"mesh/{mesh.name}", "mesh_axes": route.MESH_AXES, "cameras": cameras}), "utf-8")
        finish(stage, scan, report, args.scale)
        shutil.move(str(stage), str(dest))
    show(dest)


def refine(args):
    base = Path(args.build).resolve(strict=True)
    report = json.loads((base / "report.json").read_text("utf-8"))
    scan = Path(report.get("scan") or base / "scan")
    if not (scan / "scan.json").is_file():
        raise ValueError(f"No reconstruction in {base}. Pass the output folder of 'build' or 'finish'.")
    if args.scale is None and args.crop is None:
        raise ValueError("Give --scale, --crop or both.")
    if args.crop and not all(math.isfinite(a) and math.isfinite(b) and a < b
                             for a, b in zip(args.crop[:3], args.crop[3:])):
        raise ValueError("Give the crop box as its low corner X Y Z and its high corner X Y Z.")
    dest = new_path(args.output)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix="photo-series-") as tmp:
        stage = Path(tmp) / "result"
        stage.mkdir()
        finish(stage, scan, {**report, "scan": str(scan)}, args.scale, args.crop)
        shutil.move(str(stage), str(dest))
    show(dest)


def show(dest):
    print(f"Model: {dest / 'model.blend'} (object 'Photo model')\nReport: {dest / 'report.md'}")


def main():
    parser = ArgumentParser(description=__doc__, epilog="")
    sub = parser.add_subparsers(dest="command", required=True)
    look = sub.add_parser("detect", epilog="", help="Name the supported software on this computer")
    look.add_argument("--json", action="store_true", help="Machine-readable output")
    new = sub.add_parser("build", epilog="", help="Reconstruct a model from a folder of photos")
    new.add_argument("photos", help="Folder with the photo series")
    new.add_argument("output", help="New output folder")
    new.add_argument("--software", choices=["auto", *ROUTES], default="auto")
    new.add_argument("--scale", metavar="FILE", help="JSON file with known distances marked in the photos")
    new.add_argument("--triangles", type=int, default=400000, help="Triangles of the detailed mesh (default 400000)")
    new.add_argument("--image-size", type=int, default=2400,
                     help="Longest photo side for COLMAP with OpenMVS in pixels (default 2400)")
    new.add_argument("--accept-coverage", action="store_true", help="Continue despite a failed coverage check")
    again = sub.add_parser("finish", epilog="", help="Set the scale or crop without a new reconstruction")
    again.add_argument("build", help="Output folder of build or an earlier finish")
    again.add_argument("output", help="New output folder")
    again.add_argument("--scale", metavar="FILE", help="JSON file with known distances marked in scan/photos")
    again.add_argument("--crop", nargs=6, type=float, metavar=("X0", "Y0", "Z0", "X1", "Y1", "Z1"),
                       help="Keep only this box, in the coordinates of the given build")
    args = parser.parse_args()
    if args.command == "detect":
        found = detect()
        if args.json:
            print(json.dumps(found, indent=2, default=str))
            return
        for name, route in found.items():
            print(f"{name}: {'ready' if route['ready'] else 'not found: ' + ', '.join(route['missing'])}")
            for program, path in route["programs"].items():
                if path:
                    print(f"  {program}: {path}")
        if not any(route["ready"] for route in found.values()):
            print(FALLBACK)
    elif args.command == "build":
        if args.triangles < 1000 or args.image_size < 640:
            parser.error("Use at least 1000 triangles and 640 pixels.")
        build(args)
    else:
        refine(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
