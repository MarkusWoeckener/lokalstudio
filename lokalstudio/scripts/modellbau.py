"""Build models from cross sections, align props to a grip and verify GLB round trips."""

import argparse
import json
from pathlib import Path
import tempfile

from studio import digest, new_path, run_blender
from modellplan import prepare


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    parts = sub.add_parser("querschnitte", help="Connect closed profiles and cut joints.")
    parts.add_argument("plan", type=Path)
    ledge = sub.add_parser("profilkante", help="Build or revise a curved subdivision casing with a ledge.")
    ledge.add_argument("plan", type=Path)
    ledge.add_argument("--szene", type=Path, help="Revise the control loops of an existing profile scene.")
    sweep = sub.add_parser("profilpfad", help="Sweep a measured profile along an editable 3D path.")
    sweep.add_argument("plan", type=Path)
    sweep.add_argument("--szene", type=Path, help="Add the part to a copy of this project scene.")
    bend = sub.add_parser("baugruppe", help="Revise the curvature of fitted parts with one editable lattice.")
    bend.add_argument("szene", type=Path)
    bend.add_argument("plan", type=Path)
    bend.add_argument("--modellplan", type=Path, required=True, help="Independent project dimension checks.")
    parts.add_argument(
        "--zwischenansichten",
        action="store_true",
        help="Render each construction stage from four fixed views.",
    )
    hold = sub.add_parser(
        "griff", help="Attach a mesh prop to a hand anchor using a defined origin, front and up direction."
    )
    hold.add_argument("szene", type=Path)
    hold.add_argument("plan", type=Path)
    fold = sub.add_parser(
        "falten", help="Add directional folds to a garment mesh as an editable shape key."
    )
    fold.add_argument("szene", type=Path)
    fold.add_argument("plan", type=Path)
    drape = sub.add_parser("drape", help="Settle a pinned garment against a posed body under gravity.")
    drape.add_argument("szene", type=Path)
    drape.add_argument("plan", type=Path, help="JSON with body, garment, pin_group and bending_stiffness.")
    hair = sub.add_parser("frisur", help="Grow hair from scalp guides and optionally bake tip motion.")
    hair.add_argument("szene", type=Path)
    hair.add_argument("plan", type=Path, help="JSON with scalp, guides, density_per_cm2 and optional simulate.")
    check = sub.add_parser(
        "rueckimport", help="Import a GLB into an empty Blender scene and compare it with the source."
    )
    check.add_argument("szene", type=Path)
    check.add_argument("glb", type=Path)
    check.add_argument("--objekt", action="append", required=True)
    check.add_argument(
        "--toleranz",
        type=float,
        default=0.00001,
        help="Geometry and origin tolerance in Blender units.",
    )
    for cmd in (parts, ledge, sweep, bend, hold, fold, drape, hair, check):
        cmd.add_argument("ausgabe")
    a = p.parse_args()
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        # Stage beside the final directory so Blender's relative asset paths
        # keep the same depth when the completed project is published.
        dest = Path(tmp)
        if a.cmd == "rueckimport":
            inputs = {"szene": a.szene, "glb": a.glb}
            plan = dict(glb=str(a.glb.resolve(strict=True)), objekte=a.objekt, toleranz=a.toleranz)
        else:
            inputs = {"plan": a.plan}
            if getattr(a, "szene", None):
                inputs["szene"] = a.szene
            plan = json.loads(a.plan.read_text(encoding="utf-8-sig"))
            if a.cmd == "querschnitte":
                plan["zwischenansichten"] = a.zwischenansichten
        plan["eingaben"] = {
            k: {"datei": str(path.resolve()), "sha256": digest(path)} for k, path in inputs.items()
        }
        (dest / "auftrag.json").write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf8")
        run_blender("modellbau_blender.py", [a.cmd, dest], getattr(a, "szene", None))
        report = json.loads((dest / "befund.json").read_text(encoding="utf8"))
        if a.cmd == "baugruppe":
            dimensions = prepare(a.modellplan)
            if not any(step.get("masse") for step in dimensions["schritte"]):
                raise ValueError("Include a measured project dimension in the model plan.")
            dimensions.update(frame=None, szene="modell.blend", szene_sha256=digest(dest / "modell.blend"))
            record = dest / "modellplan.json"
            record.write_text(json.dumps(dimensions), encoding="utf8")
            run_blender("modellplan_blender.py", [record], dest / "modell.blend")
            report["dimensions_passed"] = json.loads(record.read_text("utf8"))["masspruefung_bestanden"]
            report["bestanden"] &= report["dimensions_passed"]
            (dest / "befund.json").write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf8")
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
