"""Calibrate local panel ratings, prioritize corrections and compare review rounds."""

from cli_help import ArgumentParser
from plan_fields import plan_fields
import json
import math
from pathlib import Path
import statistics

from abnahme import read, save
from studio import digest, new_path


DECISION_TEXT = {
    "Kalibrierung nachprüfen": "Recheck the calibration.",
    "Unklare oder strittige Beobachtung nachprüfen": "Recheck unclear or disputed observations.",
    "Panelwiderspruch nachprüfen": "Recheck conflicting panel ratings.",
    "Pflichtmerkmale erfüllt": "All required features passed.",
    "Gleiche Fassung erneut gemessen": "The same revision was measured again.",
    "Kein belegter Fortschritt": "No measurable progress.",
    "Priorisierte Korrektur": "Correct the following features in priority order.",
}


def evaluation(root, item):
    path = (root / item["bericht"]).resolve(strict=True)
    filehash = digest(path)
    if item.get("bericht_sha256", filehash) != filehash:
        raise ValueError("The panel report was replaced.")
    data = read(path)
    candidate = item["kandidat"]
    if (not data.get("modell") and data.get("quelle") != "Pixelmessung") or candidate not in data.get("kandidaten", {}):
        raise ValueError("Provide a complete automated panel result with a named candidate.")
    by_name = {}
    reviewers = None
    for criterion in data["criteria"]:
        name = criterion["criterion"]
        verdict = data["kandidaten"][candidate]["kriterien"][name]
        roles = {r["reviewer"]: r["bewertungen"][candidate] for r in criterion["observations"]}
        values = [r["wert"] for r in roles.values()]
        if len(roles) < 2 or len(roles) != len(criterion["observations"]) or name in by_name:
            raise ValueError("Each criterion and reviewer role must be unique.")
        if reviewers is not None and reviewers != set(roles):
            raise ValueError("Reviewer roles differ between criteria.")
        reviewers = set(roles)
        minimum = data["panelregeln"].get(name, {}).get("minimum", 3)
        if (
            type(minimum) is not int
            or minimum not in (1, 2, 3)
            or any(v is not None and (type(v) is not int or not 0 <= v <= 3) for v in values)
        ):
            raise ValueError("Rating outside the panel scale.")
        status = (
            "erfüllt"
            if all(v is not None and v >= minimum for v in values)
            else "verfehlt"
            if all(v is not None and v < minimum for v in values)
            else "Nachprüfung"
        )
        if verdict["minimum"] != minimum or verdict["status"] != status or values != verdict["werte"]:
            raise ValueError("Individual scores disagree with the verdict for " + name)
        by_name[name] = dict(
            status=status,
            minimum=minimum,
            rollen=roles,
            mittel=None if None in values else statistics.mean(values),
            schweregrad=data["panelregeln"].get(name, {}).get("schweregrad", "erheblich"),
        )
    settings = {
        "modell": data["modell"],
        "regeln": data["panelregeln"],
        "rollen": sorted(next(iter(by_name.values()))["rollen"]),
        "kriterien": sorted(by_name),
    }

    def timing(name):
        if name in data.get("filmproben", {}):
            sample = data["filmproben"][name]
            return {"frames": [r["frame"] for r in sample["zeitmarken"]], "region": sample["region"]}

    settings["film"] = timing(candidate)
    settings["rollenprofile"] = {
        role: data.get("rollenprofile", {}).get(role) for role in settings["rollen"]
    }
    return dict(
        bericht=str(path),
        bericht_sha256=filehash,
        kandidat=candidate,
        sha256=data["quellen"][candidate]["sha256"],
        referenz_sha256=data["quellen"]["reference"]["sha256"],
        kriterien=by_name,
        auswertung_stop=data["stop"],
    ), settings


def compare(root, plan):
    rounds = []
    for item in plan["runden"]:
        row, settings = evaluation(root, item)
        if rounds and (settings != baseline or row["referenz_sha256"] != rounds[0]["referenz_sha256"]):
            raise ValueError(
                "Use the same model, reference, reviewer roles, criteria, crops and frame selection across rounds."
            )
        rounds.append(row)
        baseline = settings
    if not rounds:
        raise ValueError("Provide at least one review round.")
    controls = []
    coverage = {name: set() for name in baseline["kriterien"]}
    known = {}
    for item in plan.get("kalibrierung", []):
        row, settings = evaluation(root, item)
        if settings != baseline:
            raise ValueError(
                "Calibration requires the same roles, criteria, crops and rating thresholds."
            )
        if any(
            (row["referenz_sha256"], row["sha256"]) == (r["referenz_sha256"], r["sha256"]) for r in rounds
        ):
            raise ValueError("Use separate control samples for calibration.")
        if not item["soll"] or set(item["soll"]) - coverage.keys():
            raise ValueError("Invalid calibration criteria.")
        results = []
        for name, expected in item["soll"].items():
            if expected not in ("erfüllt", "verfehlt"):
                raise ValueError(
                    "Give each control image a feature that is expected to pass or fail."
                )
            identity = row["referenz_sha256"], row["sha256"], name
            if known.setdefault(identity, expected) != expected:
                raise ValueError("Conflicting expectations for the same control sample.")
            coverage[name].add(expected)
            criterion = row["kriterien"][name]
            roles = {
                r: v["wert"] is not None
                and ((v["wert"] >= criterion["minimum"]) == (expected == "erfüllt"))
                for r, v in criterion["rollen"].items()
            }
            results.append(
                dict(kriterium=name, soll=expected, ist=criterion["status"], rollen_bestanden=roles)
            )
        controls.append(
            dict(
                bericht=row["bericht"],
                bericht_sha256=row["bericht_sha256"],
                kandidat=row["kandidat"],
                kandidat_sha256=row["sha256"],
                ergebnisse=results,
            )
        )
    missing = [name for name, pair in coverage.items() if controls and len(pair) != 2]
    calibrated = (
        not missing
        and all(all(v["rollen_bestanden"].values()) for check in controls for v in check["ergebnisse"])
        if controls
        else None
    )
    level = {"kritisch": 0, "erheblich": 1, "gering": 2}
    caps = plan.get("obergrenzen", {})
    if set(caps) - coverage.keys() or any(not math.isfinite(v) or not 0 <= v <= 3 for v in caps.values()):
        raise ValueError("Specify an upper limit on the 0–3 report scale for each named criterion.")
    noise = plan.get("aenderungstoleranz", 0)
    if not math.isfinite(noise) or not 0 <= noise <= 3:
        raise ValueError("Specify a change tolerance on the 0–3 report scale.")
    for index, row in enumerate(rounds):
        previous = rounds[index - 1] if index else None
        pending = []
        changes = []
        means = []
        active_caps = []
        stable = bool(previous)
        for name, v in row["kriterien"].items():
            if v["mittel"] is not None:
                means.append(v["mittel"])
            if v["status"] != "erfüllt":
                pending.append(name)
            if name in caps and v["status"] == "verfehlt":
                active_caps.append(caps[name])
            if previous:
                before = previous["kriterien"][name]
                if before["status"] != v["status"]:
                    changes.append(dict(kriterium=name, vorher=before["status"], jetzt=v["status"]))
                # A shift between reviewers can cancel out in the mean.
                pairs = [(b["wert"], v["rollen"][role]["wert"]) for role, b in before["rollen"].items()]
                if before["status"] != v["status"] or any(
                    a is None or b is None or abs(a - b) > noise for a, b in pairs
                ):
                    stable = False

        def priority(name):
            v = row["kriterien"][name]
            return (
                level[v["schweregrad"]],
                -(v["minimum"] - v["mittel"]) if v["mittel"] is not None else -4,
            )

        pending.sort(key=priority)
        score = statistics.mean(means) if len(means) == len(row["kriterien"]) else None
        row.update(
            punkte_mittel=score,
            wirksame_obergrenze=min(active_caps, default=None),
            punkte_nach_obergrenze=min([score, *active_caps]) if score is not None else None,
            naechste_merkmale=pending,
            geaenderte_befunde=changes,
        )
        if calibrated is False:
            action = "Kalibrierung nachprüfen"
        elif any(v["status"] == "Nachprüfung" for v in row["kriterien"].values()):
            action = "Unklare oder strittige Beobachtung nachprüfen"
        elif not pending:
            action = "Panelwiderspruch nachprüfen" if row["auswertung_stop"] else "Pflichtmerkmale erfüllt"
        elif stable:
            action = (
                "Gleiche Fassung erneut gemessen"
                if row["sha256"] == previous["sha256"]
                else "Kein belegter Fortschritt"
            )
        else:
            action = "Priorisierte Korrektur"
        row["entscheidung"] = action
        row["finding"] = DECISION_TEXT[action]
    return dict(
        runden=rounds,
        kalibrierung=controls,
        kalibrierung_bestanden=calibrated,
        fehlende_kontrollpaare=missing,
        entscheidung=rounds[-1]["entscheidung"],
    )


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("bericht", metavar="report")
    p.add_argument("--binding", "--verbindlich", dest="verbindlich", action="store_true")
    a = p.parse_args()
    report = compare(a.plan.resolve().parent, plan_fields(read(a.plan), 'rounds'))
    save(new_path(a.bericht), report)
    last = report["runden"][-1]
    print(last["finding"], *last["naechste_merkmale"], sep="\n")
    return 2 if a.verbindlich and last["entscheidung"] != "Pflichtmerkmale erfüllt" else 0


if __name__ == "__main__":
    raise SystemExit(main())
