"""Technische Querschnittsmodelle bauen, Requisiten am Griff ausrichten und GLB rückprüfen."""

import argparse
import json
from pathlib import Path
import tempfile

from studio import digest, new_path, run_blender


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    parts = sub.add_parser("querschnitte", help="Geschlossene Profile verbinden und Fugen ausschneiden.")
    parts.add_argument("plan", type=Path)
    parts.add_argument(
        "--zwischenansichten",
        action="store_true",
        help="Jeden Bauzustand aus vier fest gerahmten Richtungen rendern.",
    )
    hold = sub.add_parser(
        "griff", help="Mesh-Requisite mit definiertem Ursprung, Vorne und Oben am Handanker führen."
    )
    hold.add_argument("szene", type=Path)
    hold.add_argument("plan", type=Path)
    fold = sub.add_parser(
        "falten", help="Gerichtete Falten als editierbaren Formschlüssel in ein Kleidungsmesh einarbeiten."
    )
    fold.add_argument("szene", type=Path)
    fold.add_argument("plan", type=Path)
    check = sub.add_parser(
        "rueckimport", help="GLB in eine leere Blender-Szene laden und gegen die Quelle prüfen."
    )
    check.add_argument("szene", type=Path)
    check.add_argument("glb", type=Path)
    check.add_argument("--objekt", action="append", required=True)
    check.add_argument(
        "--toleranz",
        type=float,
        default=0.00001,
        help="Geometrie- und Ursprungstoleranz in Blender-Einheiten.",
    )
    for cmd in (parts, hold, fold, check):
        cmd.add_argument("ausgabe")
    a = p.parse_args()
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        dest = Path(tmp) / "ergebnis"
        dest.mkdir()
        if a.cmd == "rueckimport":
            inputs = {"szene": a.szene, "glb": a.glb}
            plan = dict(glb=str(a.glb.resolve(strict=True)), objekte=a.objekt, toleranz=a.toleranz)
        else:
            inputs = {"plan": a.plan}
            if a.cmd in ("griff", "falten"):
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
