"""Calibrate local panel ratings, prioritize corrections and compare review rounds."""

from cli_help import ArgumentParser
from plan_fields import plan_fields
import json
import math
from pathlib import Path
import statistics

from acceptance import read, save
from studio import digest, new_path


DECISION_TEXT = {
    "recheck_calibration": "Recheck the calibration.",
    "recheck_observations": "Recheck unclear or disputed observations.",
    "recheck_panel_conflict": "Recheck conflicting panel ratings.",
    "required_features_passed": "All required features passed.",
    "same_revision_measured_again": "The same revision was measured again.",
    "no_measurable_progress": "No measurable progress.",
    "prioritized_correction": "Correct the following features in priority order.",
}
# Calibration targets: the shared status vocabulary plus the earlier met/missed spelling.
EXPECTED = {"passed": "passed", "failed": "failed", "met": "passed", "missed": "failed"}


def evaluation(root, item):
    path = (root / item["report"]).resolve(strict=True)
    filehash = digest(path)
    if item.get("report_sha256", filehash) != filehash:
        raise ValueError("The panel report was replaced.")
    # Panel reports written before the English vocabulary use German keys and values.
    data = plan_fields(read(path), "panel_report", english=True)
    candidate = item["candidate"]
    if (not data.get("model") and data.get("source") != "pixel_measurement") or candidate not in data.get("candidates", {}):
        raise ValueError("Provide a complete automated panel result with a named candidate.")
    by_name = {}
    reviewers = None
    for criterion in data["criteria"]:
        name = criterion["criterion"]
        verdict = data["candidates"][candidate]["criteria"][name]
        roles = {r["reviewer"]: r["ratings"][candidate] for r in criterion["observations"]}
        values = [r["score"] for r in roles.values()]
        if len(roles) < 2 or len(roles) != len(criterion["observations"]) or name in by_name:
            raise ValueError("Each criterion and reviewer role must be unique.")
        if reviewers is not None and reviewers != set(roles):
            raise ValueError("Reviewer roles differ between criteria.")
        reviewers = set(roles)
        minimum = data["panel_rules"].get(name, {}).get("minimum", 3)
        if (
            type(minimum) is not int
            or minimum not in (1, 2, 3)
            or any(v is not None and (type(v) is not int or not 0 <= v <= 3) for v in values)
        ):
            raise ValueError("Rating outside the panel scale.")
        status = (
            "passed"
            if all(v is not None and v >= minimum for v in values)
            else "failed"
            if all(v is not None and v < minimum for v in values)
            else "recheck"
        )
        if verdict["minimum"] != minimum or verdict["status"] != status or values != verdict["scores"]:
            raise ValueError("Individual scores disagree with the verdict for " + name)
        by_name[name] = dict(
            status=status,
            minimum=minimum,
            roles=roles,
            mean=None if None in values else statistics.mean(values),
            severity=data["panel_rules"].get(name, {}).get("severity", "significant"),
        )
    settings = {
        "model": data["model"],
        "rules": data["panel_rules"],
        "roles": sorted(next(iter(by_name.values()))["roles"]),
        "criteria": sorted(by_name),
    }

    def timing(name):
        if name in data.get("film_samples", {}):
            sample = data["film_samples"][name]
            return {"frames": [r["frame"] for r in sample["timestamps"]], "region": sample["region"]}

    settings["film"] = timing(candidate)
    settings["role_profiles"] = {
        role: data.get("role_profiles", {}).get(role) for role in settings["roles"]
    }
    return dict(
        report=str(path),
        report_sha256=filehash,
        candidate=candidate,
        sha256=data["sources"][candidate]["sha256"],
        reference_sha256=data["sources"]["reference"]["sha256"],
        criteria=by_name,
        review_stop=data["stop"],
    ), settings


def compare(root, plan):
    rounds = []
    for item in plan["rounds"]:
        row, settings = evaluation(root, item)
        if rounds and (settings != baseline or row["reference_sha256"] != rounds[0]["reference_sha256"]):
            raise ValueError(
                "Use the same model, reference, reviewer roles, criteria, crops and frame selection across rounds."
            )
        rounds.append(row)
        baseline = settings
    if not rounds:
        raise ValueError("Provide at least one review round.")
    controls = []
    coverage = {name: set() for name in baseline["criteria"]}
    known = {}
    for item in plan.get("calibration", []):
        row, settings = evaluation(root, item)
        if settings != baseline:
            raise ValueError(
                "Calibration requires the same roles, criteria, crops and rating thresholds."
            )
        if any(
            (row["reference_sha256"], row["sha256"]) == (r["reference_sha256"], r["sha256"]) for r in rounds
        ):
            raise ValueError("Use separate control samples for calibration.")
        if not item["expected"] or set(item["expected"]) - coverage.keys():
            raise ValueError("Invalid calibration criteria.")
        results = []
        for name, expected in item["expected"].items():
            if expected not in EXPECTED:
                raise ValueError(
                    "Give each control image a feature that is expected to pass or fail."
                )
            expected = EXPECTED[expected]
            identity = row["reference_sha256"], row["sha256"], name
            if known.setdefault(identity, expected) != expected:
                raise ValueError("Conflicting expectations for the same control sample.")
            coverage[name].add(expected)
            criterion = row["criteria"][name]
            roles = {
                r: v["score"] is not None
                and ((v["score"] >= criterion["minimum"]) == (expected == "passed"))
                for r, v in criterion["roles"].items()
            }
            results.append(
                dict(criterion=name, expected=expected, actual=criterion["status"], roles_passed=roles)
            )
        controls.append(
            dict(
                report=row["report"],
                report_sha256=row["report_sha256"],
                candidate=row["candidate"],
                candidate_sha256=row["sha256"],
                results=results,
            )
        )
    missing = [name for name, pair in coverage.items() if controls and len(pair) != 2]
    calibrated = (
        not missing
        and all(all(v["roles_passed"].values()) for check in controls for v in check["results"])
        if controls
        else None
    )
    level = {"critical": 0, "significant": 1, "minor": 2}
    caps = plan.get("upper_limits", {})
    if set(caps) - coverage.keys() or any(not math.isfinite(v) or not 0 <= v <= 3 for v in caps.values()):
        raise ValueError("Specify an upper limit on the 0–3 report scale for each named criterion.")
    noise = plan.get("change_tolerance", 0)
    if not math.isfinite(noise) or not 0 <= noise <= 3:
        raise ValueError("Specify a change tolerance on the 0–3 report scale.")
    for index, row in enumerate(rounds):
        previous = rounds[index - 1] if index else None
        pending = []
        changes = []
        means = []
        active_caps = []
        stable = bool(previous)
        for name, v in row["criteria"].items():
            if v["mean"] is not None:
                means.append(v["mean"])
            if v["status"] != "passed":
                pending.append(name)
            if name in caps and v["status"] == "failed":
                active_caps.append(caps[name])
            if previous:
                before = previous["criteria"][name]
                if before["status"] != v["status"]:
                    changes.append(dict(criterion=name, before=before["status"], now=v["status"]))
                # A shift between reviewers can cancel out in the mean.
                pairs = [(b["score"], v["roles"][role]["score"]) for role, b in before["roles"].items()]
                if before["status"] != v["status"] or any(
                    a is None or b is None or abs(a - b) > noise for a, b in pairs
                ):
                    stable = False

        def priority(name):
            v = row["criteria"][name]
            return (
                level[v["severity"]],
                -(v["minimum"] - v["mean"]) if v["mean"] is not None else -4,
            )

        pending.sort(key=priority)
        score = statistics.mean(means) if len(means) == len(row["criteria"]) else None
        row.update(
            mean_score=score,
            active_upper_limit=min(active_caps, default=None),
            score_after_limit=min([score, *active_caps]) if score is not None else None,
            next_features=pending,
            changed_findings=changes,
        )
        if calibrated is False:
            action = "recheck_calibration"
        elif any(v["status"] == "recheck" for v in row["criteria"].values()):
            action = "recheck_observations"
        elif not pending:
            action = "recheck_panel_conflict" if row["review_stop"] else "required_features_passed"
        elif stable:
            action = (
                "same_revision_measured_again"
                if row["sha256"] == previous["sha256"]
                else "no_measurable_progress"
            )
        else:
            action = "prioritized_correction"
        row["decision"] = action
        row["finding"] = DECISION_TEXT[action]
    return dict(
        rounds=rounds,
        calibration=controls,
        calibration_passed=calibrated,
        missing_control_pairs=missing,
        decision=rounds[-1]["decision"],
    )


def main():
    p = ArgumentParser(description=__doc__)
    p.add_argument("plan", type=Path)
    p.add_argument("bericht", metavar="report")
    p.add_argument("--binding", "--verbindlich", dest="verbindlich", action="store_true")
    a = p.parse_args()
    report = compare(a.plan.resolve().parent, plan_fields(read(a.plan), 'rounds', english=True))
    save(new_path(a.bericht), report)
    last = report["rounds"][-1]
    print(last["finding"], *last["next_features"], sep="\n")
    return 2 if a.verbindlich and last["decision"] != "required_features_passed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
