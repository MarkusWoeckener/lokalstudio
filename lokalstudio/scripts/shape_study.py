"""Build a figure from two aligned silhouettes, model and revise a portrait, create a fitted garment or turn a prop on a lathe."""
from cli_help import ArgumentParser
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

from studio import new_path, run_blender


def load_mask(path, mode):
    with Image.open(path) as im:
        if mode == "alpha" and "A" not in im.getbands():
            raise ValueError(f"Missing alpha channel: {path}")
        raw = np.array(im.getchannel("A") if mode == "alpha" else im.convert("L"))
    mask = raw < 128 if mode == "dunkel" else raw >= 128
    if not mask.any() or mask.all():
        raise ValueError(f"No isolated silhouette: {path}")
    return mask


def silhouette_fit(reference, candidate, overlay_path):
    if reference.shape != candidate.shape:
        raise ValueError("Contour comparison requires images of the same dimensions.")
    overlap = reference & candidate
    combined = np.stack([reference, candidate, overlap], axis=-1).astype(np.uint8)*255
    Image.fromarray(combined).save(overlay_path)
    return {"iou": round(float(overlap.sum() / (reference | candidate).sum()), 4),
            "gemeinsam_px": int(overlap.sum()), "fehlen_px": int((reference & ~candidate).sum()),
            "zusaetzlich_px": int((candidate & ~reference).sum())}


def runs(row):
    edges = np.diff(np.r_[False, row, False].astype(int))
    return zip(np.where(edges == 1)[0], np.where(edges == -1)[0])


def profile(row):
    # Each contiguous span is a diameter. Gaps between limbs stay open.
    dist = np.full(len(row), 4.0)
    x = np.arange(len(row)) + 0.5
    for first, end in runs(row):
        d = ((x - (first+end)/2) / ((end-first)/2))**2
        dist = np.minimum(dist, d)
    return dist


def surface_net(field):
    shape = np.array(field.shape) - 1
    offsets = np.array(list(itertools.product((0, 1), repeat=3)))
    samples = np.stack([field[tuple(slice(a, a+n) for a, n in zip(off, shape))]
                        for off in offsets], axis=-1)
    cut = (samples.min(axis=-1) <= 0) & (samples.max(axis=-1) > 0)
    cells = np.argwhere(cut)
    sample = samples[cut]
    sums = np.zeros((len(cells), 3))
    counts = np.zeros(len(cells))
    for a, first in enumerate(offsets):
        for b in range(a+1, 8):
            step = offsets[b] - first
            if np.abs(step).sum() != 1:
                continue
            change = (sample[:,a] > 0) != (sample[:,b] > 0)
            va, vb = sample[change,a], sample[change,b]
            sums[change] += first + (va / (va-vb))[:,None] * step
            counts[change] += 1
    vertices = cells + sums / counts[:,None]
    ids = np.full(shape, -1, dtype=np.int32)
    ids[cut] = np.arange(len(cells))
    faces = []
    for axis in range(3):
        _, b, c = np.roll(np.identity(3, dtype=int), -axis, axis=0)
        edges = np.argwhere(np.diff((field>0).astype(np.int8), axis=axis))
        if not len(edges):
            continue
        corners = np.stack([ids[tuple((edges+shift).T)] for shift in (-b-c, -c, 0*b, -b)], axis=1)
        invert = field[tuple(edges.T)] <= 0
        corners[invert] = corners[invert, ::-1]
        faces.append(corners)
    if not len(vertices) or not faces:
        raise ValueError("The silhouettes do not define a body.")
    indices = np.concatenate(faces)
    if indices.min() < 0:
        raise ValueError("The outline extends beyond the model grid.")
    return vertices, indices


def silhouette_mesh(args, staging=None):
    """Intersect elliptical sections of a front and side silhouette. With staging, also record the fit."""
    if not 32 <= args.raster <= 140 or not math.isfinite(args.hoehe) or args.hoehe <= 0:
        raise ValueError("Specify a grid height of 32–140 and a positive physical height.")
    front, side = (load_mask(f, args.maske) for f in (args.front, args.seite))
    if front.shape[0] != side.shape[0]:
        raise ValueError("References need the same pixel height, baseline and scale.")
    top, bottom = np.where(front.any(axis=1) | side.any(axis=1))[0][[0,-1]]
    if max(abs(np.where(mask.any(axis=1))[0][0]-top) for mask in (front, side)) > 2 or any(
            bottom-np.where(mask.any(axis=1))[0][-1] > 2 for mask in (front, side)):
        raise ValueError("Align the top and baseline of both silhouettes first.")
    scale = args.raster / (bottom-top+1)
    def crop(mask):
        left, right = np.where(mask.any(axis=0))[0][[0,-1]]
        region = mask[top:bottom+1,left:right+1]
        w = max(2, round(region.shape[1]*scale))
        if w > 256:
            raise ValueError("The subject is too wide for the selected grid. Reduce the grid height.")
        return np.array(Image.fromarray(region.astype('uint8')*255).resize((w, args.raster),
                        Image.Resampling.BOX)) >= 128
    front, side = map(crop, (front, side))
    nx, ny, nz = front.shape[1], side.shape[1], args.raster
    field = np.full((nx+2, ny+2, nz+2), -2.0, dtype=np.float32)
    for z in range(nz):
        # Right on the side sheet corresponds to +Y, right on the front sheet to +X.
        field[1:-1,1:-1,z+1] = 1 - profile(front[-1-z])[:,None] - profile(side[-1-z])[None,:]
    # A subpixel change in a drawn outline otherwise produces a visible ridge across the torso.
    field = np.clip(field,-1,1)
    for axis in (0,1,2,2):
        along = np.swapaxes(field,axis,0)
        pad = np.pad(along,((2,2),(0,0),(0,0)),constant_values=-1)
        along[:] = (pad[:-4]+4*pad[1:-3]+6*pad[2:-2]+4*pad[3:-1]+pad[4:])/16
    # At a saddle a single dual edge can touch four faces. A nearby isovalue
    # separates the branches without introducing a hole into the character.
    for level in (0, .01, -.01, .02, -.02, .04, -.04, .08, -.08):
        raw, faces = surface_net(field-level)
        edges = np.sort(np.stack([faces, np.roll(faces, -1, axis=1)],axis=-1).reshape(-1,2),axis=1)
        _, uses = np.unique(edges, return_counts=True, axis=0)
        if np.all(uses == 2):
            break
    else:
        raise ValueError("The outlines produce ambiguous branches. Change the grid height or silhouette.")
    vertices = raw - np.array([(nx+1)/2, (ny+1)/2, raw[:,2].min()])
    vertices *= args.hoehe / vertices[:,2].max()
    if staging is None:
        return vertices, faces
    fit = {}
    for name, mask, axis in [("front", front, 0), ("seite", side, 1)]:
        # Supersample to avoid integer pixel bias on sloping or short edges.
        w, h = mask.shape[1], mask.shape[0]
        projected = Image.new("L", (w*4, h*4))
        draw = ImageDraw.Draw(projected)
        xy = np.column_stack(((raw[:,axis]-0.5)*4, (h+0.5-raw[:,2])*4))
        for face in faces:
            draw.polygon([tuple(v) for v in xy[face]], fill=255)
        actual = np.array(projected.resize((w,h), Image.Resampling.BOX)) >= 128
        fit[name] = silhouette_fit(mask, actual, staging / (name+"-ueberlagerung.png"))["iou"]
    report = {"rasterhoehe":args.raster,"hoehe_m":args.hoehe,"silhouetten_iou":fit,"isowert":level,
              "front":str(args.front.resolve()),"seite":str(args.seite.resolve()),
              "querschnitt":"An ellipse for each contiguous span of width and depth"}
    (staging/"reference-comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return vertices, faces


def figur(args, staging, tmp):
    vertices, faces = silhouette_mesh(args, staging)
    data = tmp / "figur.npz"
    np.savez(data, vertices=vertices, faces=faces)
    run_blender("shape_study_blender.py", ["figur", staging, data])


def example_masks(staging):
    # Synthetic orthographic design sheets share the same head and floor levels.
    for front in (True, False):
        im = Image.new("L",(180 if front else 90, 240))
        draw = ImageDraw.Draw(im)
        if front:
            draw.ellipse((77,7,103,40),fill=255)
            draw.polygon([(82,35),(98,35),(98,42),(116,49),(122,62),(135,97),(149,122),
                          (148,129),(141,132),(133,125),(119,103),(107,79),(104,95),
                          (109,119),(109,137),(103,172),(102,207),(107,223),(105,230),
                          (89,230),(88,222),(89,196),(88,169),(86,139),(84,164),
                          (78,198),(72,222),(72,230),(53,230),(53,225),(61,210),
                          (63,183),(67,157),(69,133),(69,118),(76,95),(73,77),
                          (59,104),(46,128),(39,132),(33,126),(34,119),(48,94),
                          (61,59),(64,51),(82,42)], fill=255)
        else:
            draw.ellipse((33,7,60,40),fill=255)
            draw.polygon([(35,26),(29,30),(33,33),(33,37),(40,39),(38,45),
                          (34,49),(27,61),(29,80),(32,95),(28,112),(29,123),(32,138),
                          (34,155),(31,176),(34,197),(38,217),(25,222),(24,230),
                          (52,230),(54,220),(51,199),(52,173),(58,146),(62,129),
                          (64,114),(59,97),(57,86),(62,68),(60,54),(50,42),(51,33)],fill=255)
        im.save(staging/("front.png" if front else "seite.png"))


def main():
    cli = ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="op", required=True)
    sheets = sub.add_parser("templates", aliases=["vorlagen"], help="Generate two practice silhouettes")
    sheets.set_defaults(op="vorlagen")
    outlines = sub.add_parser("compare-contours", aliases=["konturvergleich"], help="Compare two aligned silhouettes")
    outlines.set_defaults(op="konturvergleich")
    outlines.add_argument("referenz", metavar="reference", type=Path)
    outlines.add_argument("kandidat", metavar="candidate", type=Path)
    for option, legacy in (("--reference-mask", "--referenzmaske"), ("--candidate-mask", "--kandidatmaske")):
        outlines.add_argument(option, legacy, dest=legacy[2:], value_aliases={"light":"hell", "dark":"dunkel"}, choices=["hell", "dunkel", "alpha"], default="alpha")
    fig = sub.add_parser("figure", aliases=["figur"], help="Build a figure from binary front and side silhouettes")
    fig.set_defaults(op="figur")
    fig.add_argument("--front", type=Path, required=True)
    fig.add_argument("--side", "--seite", dest="seite", type=Path, required=True)
    fig.add_argument("--mask", "--maske", dest="maske", value_aliases={"light":"hell", "dark":"dunkel"}, choices=["hell","dunkel","alpha"], default="hell")
    fig.add_argument("--height", "--hoehe", dest="hoehe", type=float, required=True, help="Model height in metres")
    fig.add_argument("--grid", "--raster", dest="raster", type=int, default=80, help="Vertical sampling resolution (32–140)")
    face = sub.add_parser("face", aliases=["gesicht"], help="Build and refine an editable portrait from registered project references")
    face.set_defaults(op="gesicht")
    face.add_argument("plan", type=Path)
    poses = sub.add_parser("face-poses", help="Add editable blink and mouth controls to a saved portrait")
    poses.set_defaults(op="face-poses")
    poses.add_argument("blend", type=Path)
    revise = sub.add_parser("face-revise", help="Correct the likeness of any facial region in a saved portrait from matched view points")
    revise.set_defaults(op="face-revise")
    revise.add_argument("blend", type=Path)
    revise.add_argument("--revision", type=Path, required=True, help="JSON file with the finding and its view corrections")
    correction = sub.add_parser("face-correction", aliases=["gesicht-korrektur"],
                                help="Transfer the current sculpt of a saved portrait to its target again")
    correction.set_defaults(op="gesicht-korrektur")
    correction.add_argument("blend", type=Path)
    correction.add_argument("--full", "--gesamt", dest="gesamt", action="store_true",
                            help="Rebuild the complete transfer instead of the changed regions")
    dress = sub.add_parser("garment", aliases=["kleidung"], help="Derive a fitted garment from part of the body surface")
    dress.set_defaults(op="kleidung")
    dress.add_argument("blend", type=Path)
    dress.add_argument("--body", "--koerper", dest="koerper", required=True)
    dress.add_argument("--lower", "--unten", dest="unten", type=float, default=.50, help="Lower hem as a fraction of body height")
    dress.add_argument("--upper", "--oben", dest="oben", type=float, default=.63, help="Upper hem as a fraction of body height")
    dress.add_argument("--clearance", "--abstand", dest="abstand", type=float, default=.007, help="Clearance in metres")
    dress.add_argument("--thickness", "--staerke", dest="staerke", type=float, default=.002, help="Fabric thickness in metres")
    prop = sub.add_parser("prop", aliases=["requisite"], help="Turn a spool with a through-hole and beveled edges")
    prop.set_defaults(op="requisite")
    prop.add_argument("--radius", type=float, default=.040, help="Outer radius in metres")
    prop.add_argument("--height", "--hoehe", dest="hoehe", type=float, default=.095, help="Height in metres")
    prop.add_argument("--bore", "--bohrung", dest="bohrung", type=float, default=.010, help="Bore radius in metres")
    prop.add_argument("--contour-error", "--konturfehler", dest="konturfehler", type=float, default=.0001, help="Maximum radial contour error in metres")
    for parser in (sheets,fig,dress,prop,outlines,face,poses,revise,correction):
        parser.add_argument("--output", "--ausgabe", dest="ausgabe", required=True)
    args = cli.parse_args()
    target = new_path(args.ausgabe)
    with tempfile.TemporaryDirectory(prefix="form-", dir=target.parent) as tmp:
        staging = Path(tmp) / "ergebnis"
        staging.mkdir()
        if args.op == "vorlagen":
            example_masks(staging)
        elif args.op == "konturvergleich":
            reference = load_mask(args.referenz, args.referenzmaske)
            candidate = load_mask(args.kandidat, args.kandidatmaske)
            report = silhouette_fit(reference, candidate, staging / "contours.png")
            report.update(referenz=str(args.referenz.resolve()), kandidat=str(args.kandidat.resolve()),
                          referenzmaske=args.referenzmaske, kandidatmaske=args.kandidatmaske)
            (staging / "contours.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"Overlap {report['iou']:.4f}, missing {report['fehlen_px']} px, extra {report['zusaetzlich_px']} px.")
        elif args.op == "figur":
            figur(args, staging, Path(tmp))
        elif args.op == "gesicht":
            from portrait import build_portrait
            build_portrait(args.plan.resolve(strict=True), staging, Path(tmp))
        elif args.op == "face-revise":
            from portrait import revise_portrait
            revise_portrait(args.blend.resolve(strict=True), args.revision.resolve(strict=True), staging)
        elif args.op == "face-poses":
            from portrait import comparison
            run_blender("portrait_poses.py", [staging], args.blend.resolve(strict=True))
            comparison(staging, stages=("neutral", "eyes-closed", "mouth-open"))
        elif args.op == "gesicht-korrektur":
            from portrait import correct_portrait
            correct_portrait(args.blend.resolve(strict=True), staging, full=args.gesamt)
        elif args.op == "kleidung":
            if not 0 <= args.unten < args.oben <= 1 or not 0 < args.staerke <= args.abstand:
                raise ValueError("Choose hems with 0 <= --unten < --oben <= 1 and thickness with 0 < --staerke <= --abstand.")
            run_blender("shape_study_blender.py", [args.op,staging,args.koerper,args.unten,
                        args.oben,args.abstand,args.staerke], args.blend)
        else:
            if not all(math.isfinite(v) for v in (args.bohrung,args.radius,args.hoehe)) or not (
                    0 < args.bohrung < .45*args.radius and args.hoehe > 0):
                raise ValueError("Choose a positive height and a bore radius greater than 0 and below 45 percent of the outer radius.")
            run_blender("shape_study_blender.py", [args.op,staging,args.radius,args.hoehe,args.bohrung,args.konturfehler])
        staging.rename(target)
    print(target)


if __name__ == "__main__":
    try:
        main()
    except (ValueError,OSError,subprocess.CalledProcessError) as error:
        print(error,file=sys.stderr)
        sys.exit(1)
