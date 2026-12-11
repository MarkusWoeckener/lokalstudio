"""Local production brief, append-only decisions, reviews and delivery checks."""

from cli_help import ArgumentParser
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess

from PIL import Image

import studio_rounds
from plan_fields import plan_fields
from studio import CUT_REPORT_SCHEMA, CUT_SOURCES_TAG, cut_report_path, cut_sources_sha256, digest, ffmpeg, legacy_name


MEDIA = {"bildgroesse": "frame_size", "ton": "audio", "tondauer_s": "audio_duration_s", "ton_rms": "audio_rms"}
FORMATS = {"frei": "any", "hoch": "portrait", "quer": "landscape", "quadrat": "square"}


def reviewed_cut(path, checksum, keeper):
    # Films exported by earlier versions keep their cut report as FILM.schnitt.json.
    report = legacy_name(cut_report_path(path), path.name + ".schnitt.json")
    if not report.is_file():
        raise ValueError(f"Missing cut report for {path}. Export it with studio.py cut.")
    raw = report.read_bytes()
    data = json.loads(raw)
    if not isinstance(data, dict) or data.get("schema") != CUT_REPORT_SCHEMA:
        raise ValueError(f"Invalid cut report: {report}")
    if data.get("sha256") != checksum:
        raise ValueError(f"The export checksum does not match the delivered video: {path}")
    segments = data.get("abschnitte")
    if not isinstance(segments, list) or not segments:
        raise ValueError(f"Invalid cut report: {report}")
    shots_by_hash = {}
    for shot, source in keeper.items():
        shots_by_hash.setdefault(source["sha256"], []).append(shot)
    linked, covered = [], set()
    frame = 0
    for index, segment in enumerate(segments, 1):
        if not isinstance(segment, list) or not segment:
            raise ValueError(f"Invalid cut segment {index}: {report}")
        segment_shots = set()
        for sha in segment:
            frame += 1
            if not isinstance(sha, str) or not re.fullmatch(r"[a-f0-9]{64}", sha):
                raise ValueError(f"Invalid source image checksum in cut segment {index}: {report}")
            for shot in shots_by_hash.get(sha, ()):
                if shot not in segment_shots:
                    linked.append(dict(shot=shot, sha256=sha, segment=index, export_frame=frame))
                    segment_shots.add(shot)
        if not segment_shots:
            raise ValueError(f"The cut segment {index} has no accepted source image: {path}")
        covered.update(segment_shots)
    if missing := keeper.keys() - covered:
        raise ValueError(f"The cut is missing accepted source images for {', '.join(sorted(missing))}: {path}")
    return linked, dict(file=report.name, sha256=hashlib.sha256(raw).hexdigest(),
                        image_sources_sha256=cut_sources_sha256(segments))


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("journal", type=Path)
    sub = cli.add_subparsers(dest="action", required=True)
    ideas = sub.add_parser("ideas", aliases=["ideen"], help="Generate three feasible concepts before choosing the shot list.")
    ideas.set_defaults(action="ideen")
    ideas.add_argument("--subject", "--motiv", dest="motiv", default="an unfamiliar shape")
    ideas.add_argument("--effect", "--wirkung", dest="wirkung", default="curiosity")
    new = sub.add_parser("start")
    new.add_argument("--idea", "--idee", dest="idee", default="Reveal the form through light and camera movement.")
    new.add_argument("--goal", "--ziel", dest="ziel")
    new.add_argument("--brief", "--auftrag", dest="auftrag", type=Path)
    new.add_argument("--reference", "--referenz", dest="referenz", default="Original form study. Render two lighting variants first.")
    log = sub.add_parser("round", aliases=["runde"])
    log.set_defaults(action="runde")
    for k, name in (("frage","question"), ("variante","variant"), ("befund","finding"),
                    ("entscheidung","decision"), ("offen","open"), ("feedback","feedback")):
        log.add_argument(
            "--" + name, *(["--" + k] if k != name else []), dest=k, required=k in ("frage", "variante", "befund", "entscheidung"), default=""
        )
    log.add_argument("--evidence", "--beleg", dest="beleg", action="append", required=True, type=Path)
    sub.add_parser("history", aliases=["stand"]).set_defaults(action="stand")
    ship = sub.add_parser("handoff", aliases=["uebergabe"])
    ship.set_defaults(action="uebergabe")
    ship.add_argument("dateien", metavar="files", nargs="+", type=Path)
    ship.add_argument("--format", value_aliases={"any":"frei", "portrait":"hoch", "landscape":"quer", "square":"quadrat"}, choices=["frei", "hoch", "quer", "quadrat"], default="frei")
    ship.add_argument("--privacy-reviewed", "--datenschutz-geprueft", dest="datenschutz_geprueft", action="store_true")
    ship.add_argument("--file-check-only", "--nur-dateipruefung", dest="nur_dateipruefung", action="store_true",
                      help="Record a technical file check without linking accepted source images.")
    ship.add_argument(
        "--remaining-issues", "--restpunkte", dest="restpunkte", default=None, help="How were previous open findings resolved or accepted?"
    )
    studio_rounds.arguments(sub)
    a = cli.parse_args()
    if a.action in ("intake", "aufnahme"):
        return studio_rounds.intake(a)
    if a.action == "ideen":
        for look, licht, kamera, test in [
            (
                "room",
                "soft window light",
                "steady medium-wide shot",
                "Can you recognize the material and silhouette immediately?",
            ),
            (
                "night",
                "rim light from the side",
                "detail shot with a later focus pull",
                "Can you distinguish the foreground from the background?",
            ),
            (
                "orbital",
                "glowing core",
                "wide shot with a slow push-in",
                "Do the door and figure establish the scale?",
            ),
        ]:
            print(
                f"{look} – {a.motiv}, intended effect: {a.wirkung}. {licht}, {kamera}. Review question: {test} Preview: run_tool.py film-workshop {look} NEW_DIRECTORY"
            )
        return
    if a.action == "start":
        plan = studio_rounds.declared(a.auftrag) if a.auftrag else None
        if not a.ziel and plan is None:
            cli.error("Provide a goal or production brief.")
        a.journal.parent.mkdir(parents=True, exist_ok=True)
        a.journal.touch(exist_ok=False)
    elif not a.journal.is_file():
        cli.error("Create a journal first.")
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(a.journal, timeout=15) as db:
        if a.action == "start":
            db.execute(
                "create table events (seq integer primary key, time text, action text, payload text)"
            )
            data = dict(idee=a.idee, ziel=a.ziel or plan["ziel"], referenz=a.referenz)
            if plan is not None:
                data["auftrag"] = plan
        elif a.action in ("probe","probenliste","progress","fortschritt","regienotiz"):
            return studio_rounds.run(db, a)
        elif a.action == "stand":
            for n, time, action, raw in db.execute("select * from events order by seq"):
                print(n, time, action, raw)
            return
        elif a.action == "runde":
            data = {
                public: getattr(a, k)
                for k, public in (("frage", "question"), ("variante", "variant"), ("befund", "finding"),
                                  ("entscheidung", "decision"), ("offen", "open"), ("feedback", "feedback"))
            }
            data["evidence"] = []
            for p in a.beleg:
                absolute = p.resolve(strict=True)
                try:
                    link = os.path.relpath(absolute, a.journal.resolve().parent)
                except ValueError:
                    link = str(absolute)
                data["evidence"].append({"file": link, "sha256": digest(absolute)})
        else:
            if not a.datenschutz_geprueft:
                cli.error("Confirm the human privacy review to approve the handoff.")
            plan = studio_rounds.current(db)
            reviewed = plan is not None and not a.nur_dateipruefung
            if plan is not None:
                db.execute("begin immediate")
                checkpoint = studio_rounds.status(db, plan, a.journal.resolve().parent)
                if checkpoint["status"] != "complete":
                    cli.error("Production brief still open: " + json.dumps(checkpoint, ensure_ascii=False))
            # Rounds recorded by earlier versions use German keys.
            rows = [
                plan_fields(json.loads(raw), "journal_round", english=True)
                for (raw,) in db.execute("select payload from events where action='runde' order by seq")
            ]
            if not rows and plan is None:
                cli.error("Provide evidence for at least one decision.")
            if any(row["open"] for row in rows) and not a.restpunkte:
                cli.error("Describe how the open findings were addressed.")
            for row in rows:
                for item in row["evidence"]:
                    if digest(a.journal.resolve().parent / item["file"]) != item["sha256"]:
                        cli.error("Review evidence changed: " + item["file"])
            keeper = checkpoint["keeper"] if reviewed else {}
            files = []
            for p in a.dateien:
                if p.stat().st_size == 0:
                    cli.error("Empty file: " + str(p))
                item = dict(file=p.name, bytes=p.stat().st_size, sha256=digest(p))
                suffix = p.suffix.lower()
                video = suffix in (".mp4", ".mov", ".webm", ".mkv")
                matches = [
                    dict(shot=shot, sha256=source["sha256"])
                    for shot, source in keeper.items() if source["sha256"] == item["sha256"]
                ]
                if not video and (suffix in (".jpg", ".jpeg", ".png", ".webp") or matches):
                    try:
                        with Image.open(p) as im:
                            im.verify()
                        with Image.open(p) as im:
                            im.load()
                            w, h = im.size
                            if 34853 in im.getexif():
                                cli.error("GPS metadata found: " + str(p))
                    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
                        cli.error(f"Invalid image: {p}: {error}")
                    if not {"frei": True, "hoch": h > w, "quer": w > h, "quadrat": w == h}[a.format]:
                        cli.error("Image format mismatch: " + str(p))
                    item["size"] = [w, h]
                    if reviewed:
                        if not matches:
                            cli.error(f"Delivered image does not match an accepted source image: {p}")
                        item["image_sources"] = matches
                elif video:
                    from film_check import streams

                    if reviewed:
                        try:
                            item["image_sources"], item["cut_report"] = reviewed_cut(p, item["sha256"], keeper)
                        except (OSError, ValueError) as error:
                            cli.error(str(error))
                    item["media"] = {MEDIA.get(k, k): v for k, v in streams(p).items()}
                    w, h = item["media"]["frame_size"]
                    if not {"frei": True, "hoch": h > w, "quer": w > h, "quadrat": w == h}[a.format]:
                        cli.error("Video format mismatch: " + str(p))
                    header = subprocess.run(
                        [ffmpeg(), "-nostdin", "-hide_banner", "-i", str(p)],
                        capture_output=True,
                        encoding="utf8",
                        errors="replace",
                    ).stderr
                    if re.search(
                        r"(?im)^\s*(?:location(?:-[a-z]+)?|com\.apple\.quicktime\.location[^:]*|gps[^:]*)\s*:",
                        header,
                    ):
                        cli.error("Location metadata in video: " + str(p))
                    if reviewed:
                        tags = re.findall(rf"(?m)^    {CUT_SOURCES_TAG}[ \t]*:[ \t]*([a-f0-9]{{64}})[ \t]*$", header)
                        if tags != [item["cut_report"]["image_sources_sha256"]]:
                            cli.error(f"The source list checksum does not match the delivered video: {p}")
                elif reviewed:
                    cli.error(f"No reviewed handoff for this file type: {p}")
                files.append(item)
            for path, item in zip(a.dateien, files):
                if digest(path) != item["sha256"]:
                    cli.error(f"Delivered file changed during the check: {path}")
            data = dict(
                files=files, privacy="confirmed_by_person", image_format=FORMATS[a.format],
                remaining_issues=a.restpunkte,
                check="verified_sources" if reviewed else "file_check",
            )
            if reviewed:
                data.update(look=plan["look"], keeper=keeper, brief_sha256=plan["auftrag_sha256"])
        db.execute(
            "insert into events(time,action,payload) values(?,?,?)",
            (now, a.action, json.dumps(data, ensure_ascii=False)),
        )
        if a.action == "start" and plan and plan.get("brief_language") == "en":
            print("Started", a.journal, "with shots:", ", ".join(shot["id"] for shot in plan["shots"]))
        else:
            print(a.action, json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
