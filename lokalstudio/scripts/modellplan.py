"""Order modeling steps by sources and assumptions, and check target dimensions on a Blender model."""

from cli_help import ArgumentParser
from plan_fields import plan_fields
import json
import math
import tempfile
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from studio import digest, new_path, run_blender


def priority(values, order, sources):
    if (not values or set(values) - set(sources) or len(order) != len(set(order)) or
            set(order) != set(values)):
        raise ValueError("List all sources used by the step in quellenvorrang.")
    return order[0]


def prepare(path):
    data = plan_fields(json.loads(path.read_text("utf-8-sig")), 'model_plan')
    refs = {}
    for key, value in data.get("quellen", {}).items():
        source = (path.parent / value["datei"]).resolve(strict=True)
        sha = digest(source)
        if value.get("sha256", sha) != sha:
            raise ValueError("Source has changed: " + key)
        refs[key] = dict(datei=str(source), sha256=sha, fundstelle=value.get("fundstelle", ""))
    steps = {}
    for s in data["schritte"]:
        name = s["name"]
        if not name.strip() or name in steps or not s["arbeit"].strip():
            raise ValueError("Each modeling step needs a unique name and a work description (arbeit).")
        if set(s.get("quellen", [])) - refs.keys():
            raise ValueError("Unknown source in " + name)
        if not s.get("quellen") and not s.get("annahme", "").strip():
            raise ValueError("Provide sources (quellen) or a design assumption (annahme): " + name)
        for feature, rule in s.get("befunde", {}).items():
            evidence = rule["aussagen"]
            source = priority(evidence, rule["quellenvorrang"], s.get("quellen", []))
            if not feature.strip() or not all(isinstance(v,str) and v.strip() for v in evidence.values()):
                raise ValueError("Specify a feature and a concrete observation for each source.")
            rule.update(massgebliche_quelle=source, arbeitsvorgabe=evidence[source])
        measures = s.get("masse", [])
        if len({item["name"] for item in measures}) != len(measures):
            raise ValueError("Use unique measurement names within each step.")
        for m in measures:
            if "belege_cm" in m:
                values = m["belege_cm"]
                order = m.get("quellenvorrang", [])
                preferred = priority(values, order, s.get("quellen", []))
                if any(not math.isfinite(v) or v<=0 for v in values.values()):
                    raise ValueError("Source measurements must be positive and finite.")
                if "soll_cm" in m and m["soll_cm"] != values[preferred]:
                    raise ValueError("Target dimension conflicts with the highest-priority source: " + preferred)
                m.update(soll_cm=values[preferred], massquelle=preferred)
            if not m["name"].strip() or not m["objekte"] or not all(isinstance(v, str) and v for v in m["objekte"]):
                raise ValueError("Specify a measurement name and Blender objects.")
            axis = m["richtung"]
            if not isinstance(axis, list) or len(axis) != 3 or not all(math.isfinite(v) for v in axis) or math.hypot(*axis) == 0:
                raise ValueError("Specify the measurement direction as a three-dimensional world vector.")
            if not(math.isfinite(m["soll_cm"]) and m["soll_cm"] > 0 and math.isfinite(m["toleranz_cm"]) and m["toleranz_cm"] >= 0):
                raise ValueError("Specify a positive target and a nonnegative tolerance in centimetres.")
        steps[name] = s
    if not steps:
        raise ValueError("Provide at least one modeling step in schritte.")
    deps = {k: v.get("nach", []) for k, v in steps.items()}
    if any(set(before) - steps.keys() for before in deps.values()):
        raise ValueError("Unknown predecessor in the model plan.")
    try:
        order = list(TopologicalSorter(deps).static_order())
    except CycleError as e:
        raise ValueError(f"Cycle in modeling steps: {e.args[1]}") from e
    return dict(ziel=data["ziel"], quellen=refs, schritte=[steps[k] for k in order], plan_sha256=digest(path))


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument("plan", type=Path)
    args.add_argument("ausgabe", metavar="output")
    args.add_argument("--scene", "--szene", dest="szene", type=Path, help="Also measure an existing model.")
    args.add_argument("--frame", type=int, help="Pose to measure (defaults to the saved frame).")
    a = args.parse_args()
    if a.frame is not None and a.szene is None:
        args.error("--frame requires --szene.")
    target = new_path(a.ausgabe)
    data = prepare(a.plan)
    data["masspruefung_bestanden"] = None
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        stage = Path(temp) / "plan"
        stage.mkdir()
        record = stage / "modellplan.json"
        if a.szene:
            if not any(s.get("masse") for s in data["schritte"]):
                args.error("To measure the model, include at least one target dimension in the plan.")
            data.update(szene=str(a.szene.resolve()), szene_sha256=digest(a.szene), frame=a.frame)
        record.write_text(json.dumps(plan_fields(data, "model_plan", english=True), ensure_ascii=False, indent=2), encoding="utf8")
        if a.szene:
            run_blender("modellplan_blender.py", [record], a.szene)
            data = plan_fields(json.loads(record.read_text("utf8")), "model_plan")
        lines = [data["ziel"]]
        for nr, s in enumerate(data["schritte"], 1):
            lines.append(f"{nr}. {s['name']} – {s['arbeit']}")
            for ref in s.get("quellen", []):
                lines.append(f"   Source {ref} · {data['quellen'][ref]['fundstelle']}")
            if s.get("annahme"):
                lines.append("   Assumption: " + s["annahme"])
            for feature, rule in s.get("befunde", {}).items():
                lines.append(f"   {feature} · {rule['massgebliche_quelle']} · {rule['arbeitsvorgabe']}")
            for m in s.get("masse", []):
                status = f"{m['ist_cm']:.3f} cm · {'within tolerance' if m['bestanden'] else 'outside tolerance'}" if "ist_cm" in m else "pending"
                lines.append(f"   {m['name']}: {m['soll_cm']} ± {m['toleranz_cm']} cm · {status}")
                if "belege_cm" in m:
                    lines.append("   Measurement source " + m["massquelle"] + " · Source values " +
                                 ", ".join(f"{key} {m['belege_cm'][key]} cm" for key in m["quellenvorrang"]))
            if s.get("sichtfrage"):
                lines.append("   Open visual check: " + s["sichtfrage"])
        summary = "\n".join(lines) + "\n"
        (stage / "modellplan.txt").write_text(summary, encoding="utf8")
        stage.rename(target)
    print(summary, end="")
    return 2 if data["masspruefung_bestanden"] is False else 0


if __name__ == "__main__":
    raise SystemExit(main())
