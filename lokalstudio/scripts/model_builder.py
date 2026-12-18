"""Build models from cross sections, align props to a grip and verify GLB round trips."""

from cli_help import ArgumentParser
from plan_fields import plan_fields
import json
from pathlib import Path
import tempfile

from studio import digest, new_path, run_blender
from model_plan import prepare


def main():
    p = ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    parts = sub.add_parser("cross-sections", aliases=["querschnitte"], help="Connect closed profiles and cut joints.")
    parts.set_defaults(cmd="querschnitte")
    parts.add_argument("plan", type=Path)
    ledge = sub.add_parser("profile-ledge", aliases=["profilkante"], help="Build or revise a curved subdivision casing with a ledge.")
    ledge.set_defaults(cmd="profilkante")
    ledge.add_argument("plan", type=Path)
    ledge.add_argument("--scene", "--szene", dest="szene", type=Path, help="Revise the control loops of an existing profile scene.")
    sweep = sub.add_parser("profile-sweep", aliases=["profilpfad"], help="Sweep a measured profile along an editable 3D path.")
    sweep.set_defaults(cmd="profilpfad")
    sweep.add_argument("plan", type=Path)
    sweep.add_argument("--scene", "--szene", dest="szene", type=Path, help="Add the part to a copy of this project scene.")
    railing = sub.add_parser("railing", help="Build a straight railing with editable length and post spacing.")
    railing.add_argument("plan", type=Path)
    modules = sub.add_parser("modular-joins", help="Place project meshes and inspect corresponding connector vertices.")
    modules.add_argument("szene", metavar="scene", type=Path)
    modules.add_argument("plan", type=Path)
    printing = sub.add_parser("print-export", help="Export millimetre STLs and measure the reimported parts.")
    printing.add_argument("szene", metavar="scene", type=Path)
    printing.add_argument("plan", type=Path)
    bend = sub.add_parser("assembly", aliases=["baugruppe"], help="Revise the curvature of fitted parts with one editable lattice.")
    bend.set_defaults(cmd="baugruppe")
    bend.add_argument("szene", metavar="scene", type=Path)
    bend.add_argument("plan", type=Path)
    bend.add_argument("--model-plan", "--modellplan", dest="modellplan", type=Path, required=True, help="Independent project dimension checks.")
    parts.add_argument(
        "--intermediate-views", "--zwischenansichten", dest="zwischenansichten",
        action="store_true",
        help="Render each construction stage from four fixed views.",
    )
    hold = sub.add_parser(
        "grip", aliases=["griff"], help="Attach a mesh prop to a hand anchor using a defined origin, front and up direction."
    )
    hold.set_defaults(cmd="griff")
    hold.add_argument("szene", metavar="scene", type=Path)
    hold.add_argument("plan", type=Path)
    fold = sub.add_parser(
        "fold", aliases=["falten"], help="Add directional folds to a garment mesh as an editable shape key."
    )
    fold.set_defaults(cmd="falten")
    fold.add_argument("szene", metavar="scene", type=Path)
    fold.add_argument("plan", type=Path)
    drape = sub.add_parser("drape", help="Settle a pinned garment against a posed body under gravity.")
    drape.add_argument("szene", metavar="scene", type=Path)
    drape.add_argument("plan", type=Path, help="JSON with body, garment, pin_group and bending_stiffness.")
    drape.add_argument(
        "--quality", choices=("preview", "standard", "final"),
        help="Solver quality. A preview takes a third to a half of the standard time but never passes the acceptance check. "
             "Defaults to the plan's quality, else standard.",
    )
    poses = sub.add_parser("body-poses", help="Rig a standing sculpt and check its standing and seated poses.")
    poses.add_argument("szene", metavar="scene", type=Path)
    poses.add_argument("plan", type=Path, help="Project landmarks, joint radii and deformation tolerances.")
    hair = sub.add_parser("hair", aliases=["frisur"], help="Grow hair from scalp guides and optionally bake tip motion.")
    hair.set_defaults(cmd="frisur")
    hair.add_argument("szene", metavar="scene", type=Path)
    hair.add_argument("plan", type=Path, help="JSON with scalp, guides, density_per_cm2 and optional simulate.")
    check = sub.add_parser(
        "reimport", aliases=["rueckimport"], help="Import a GLB into an empty Blender scene and compare it with the source."
    )
    check.set_defaults(cmd="rueckimport")
    check.add_argument("szene", metavar="scene", type=Path)
    check.add_argument("glb", type=Path)
    check.add_argument("--object", "--objekt", dest="objekt", action="append", required=True)
    check.add_argument("--region-views", type=Path, help="JSON surface samples with region, object, target and observer in Blender world space.")
    check.add_argument(
        "--tolerance", "--toleranz", dest="toleranz",
        type=float,
        default=0.00001,
        help="Geometry and origin tolerance in Blender units.",
    )
    for cmd in (parts, ledge, sweep, railing, modules, printing, bend, hold, fold, drape, poses, hair, check):
        cmd.add_argument("ausgabe", metavar="output")
    a = p.parse_args()
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        # Stage beside the final directory so Blender's relative asset paths
        # keep the same depth when the completed project is published.
        dest = Path(tmp)
        if a.cmd == "rueckimport":
            inputs = {"szene": a.szene, "glb": a.glb}
            plan = dict(glb=str(a.glb.resolve(strict=True)), objekte=a.objekt, toleranz=a.toleranz)
            if a.region_views:
                inputs["region_views"] = a.region_views
                plan["region_views"] = json.loads(a.region_views.read_text(encoding="utf-8-sig"))
        else:
            inputs = {"plan": a.plan}
            if getattr(a, "szene", None):
                inputs["szene"] = a.szene
            source = json.loads(a.plan.read_text(encoding="utf-8-sig"))
            plan = plan_fields(plan_fields(source, "build_record"), a.cmd)
            if a.cmd == "querschnitte":
                plan["zwischenansichten"] = a.zwischenansichten
            if a.cmd == "drape" and a.quality:
                plan["quality"] = a.quality
        plan["eingaben"] = {
            k: {"datei": str(path.resolve()), "sha256": digest(path)} for k, path in inputs.items()
        }
        public_plan = plan_fields(plan_fields(plan, a.cmd, english=True), "build_record", english=True)
        (dest / "brief.json").write_text(json.dumps(public_plan, ensure_ascii=False, indent=2), encoding="utf8")
        run_blender("model_builder_blender.py", [a.cmd, dest], getattr(a, "szene", None))
        report = json.loads((dest / "findings.json").read_text(encoding="utf8"))
        if a.cmd == "baugruppe":
            dimensions = prepare(a.modellplan)
            if not any(step.get("masse") for step in dimensions["schritte"]):
                raise ValueError("Include a measured project dimension in the model plan.")
            dimensions.update(frame=None, szene="model.blend", szene_sha256=digest(dest / "model.blend"))
            record = dest / "model-plan.json"
            record.write_text(json.dumps(plan_fields(dimensions, "model_plan", english=True)), encoding="utf8")
            run_blender("model_plan_blender.py", [record], dest / "model.blend")
            report["dimensions_passed"] = json.loads(record.read_text("utf8"))["dimensions_passed"]
            report["bestanden"] &= report["dimensions_passed"]
            (dest / "findings.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
        for item in report.get("kontrollstaende", []):
            folder = dest / item["ordner"]
            run_blender(
                "asset.py", [folder, "--views", "--bildraum", *report["bildraum"]], dest / item["szene"]
            )
        dest.rename(target)
    print(target)
    return 0 if report["bestanden"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
