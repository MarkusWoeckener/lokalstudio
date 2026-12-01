"""Local production brief, append-only decisions, reviews and delivery checks."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
from PIL import Image
from datetime import datetime, timezone
import studiorunden


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("journal", type=Path)
    sub = cli.add_subparsers(dest="action", required=True)
    ideas = sub.add_parser("ideen", help="Drei umsetzbare Konzepte vor Auswahl der Shotliste.")
    ideas.add_argument("--motiv", default="eine unbekannte Form")
    ideas.add_argument("--wirkung", default="Neugier")
    new = sub.add_parser("start")
    new.add_argument("--idee", default="Eine Form wird durch Licht und Kamerabewegung lesbar.")
    new.add_argument("--ziel")
    new.add_argument("--auftrag", type=Path)
    new.add_argument("--referenz", default="Eigene Formstudie; zuerst zwei Lichtvarianten rendern.")
    log = sub.add_parser("runde")
    for k in ("frage", "variante", "befund", "entscheidung", "offen", "feedback"):
        log.add_argument(
            "--" + k, required=k in ("frage", "variante", "befund", "entscheidung"), default=""
        )
    log.add_argument("--beleg", action="append", required=True, type=Path)
    sub.add_parser("stand")
    ship = sub.add_parser("uebergabe")
    ship.add_argument("dateien", nargs="+", type=Path)
    ship.add_argument("--format", choices=["frei", "hoch", "quer", "quadrat"], default="frei")
    ship.add_argument("--datenschutz-geprueft", action="store_true")
    ship.add_argument(
        "--restpunkte", default=None, help="Wie wurden zuvor offene Punkte erledigt oder akzeptiert?"
    )
    studiorunden.arguments(sub)
    a = cli.parse_args()
    if a.action == "aufnahme":
        return studiorunden.intake(a)
    if a.action == "ideen":
        for look, licht, kamera, test in [
            (
                "zimmer",
                "weiches Fensterlicht",
                "ruhige Halbtotale",
                "Sind Material und Silhouette sofort lesbar?",
            ),
            (
                "nacht",
                "seitliches Konturlicht",
                "Detail mit späterer Schärfeverlagerung",
                "Bleiben Vorder- und Hintergrund unterscheidbar?",
            ),
            (
                "orbital",
                "leuchtender Kern",
                "Totale mit langsamer Annäherung",
                "Erklären Tür und Figur die Größe?",
            ),
        ]:
            print(
                f"{look} – {a.motiv}, beabsichtigte Wirkung {a.wirkung}. {licht}, {kamera}. Prüffrage: {test} Vorschau: atelier.py {look} NEUER_ORDNER"
            )
        return
    if a.action == "start":
        plan = studiorunden.declared(a.auftrag) if a.auftrag else None
        if not a.ziel and plan is None:
            cli.error("Ein Ziel oder einen Produktionsauftrag angeben.")
        a.journal.parent.mkdir(parents=True, exist_ok=True)
        a.journal.touch(exist_ok=False)
    elif not a.journal.is_file():
        cli.error("Zuerst ein Journal anlegen.")
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(a.journal, timeout=15) as db:
        if a.action == "start":
            db.execute(
                "create table events (seq integer primary key, time text, action text, payload text)"
            )
            data = dict(idee=a.idee, ziel=a.ziel or plan["ziel"], referenz=a.referenz)
            if plan is not None:
                data["auftrag"] = plan
        elif a.action in ("probe","probenliste","fortschritt","regienotiz"):
            return studiorunden.run(db, a)
        elif a.action == "stand":
            for n, time, action, raw in db.execute("select * from events order by seq"):
                print(n, time, action, raw)
            return
        elif a.action == "runde":
            data = {
                k: getattr(a, k)
                for k in ("frage", "variante", "befund", "entscheidung", "offen", "feedback")
            }
            data["belege"] = []
            for p in a.beleg:
                absolute = p.resolve(strict=True)
                try:
                    link = os.path.relpath(absolute, a.journal.resolve().parent)
                except ValueError:
                    link = str(absolute)
                data["belege"].append({"datei": link, "sha256": digest(absolute)})
        else:
            if not a.datenschutz_geprueft:
                cli.error("Für eine freigegebene Übergabe die menschliche Datenschutzprüfung bestätigen.")
            plan = studiorunden.current(db)
            if plan is not None:
                db.execute("begin immediate")
                checkpoint = studiorunden.status(db, plan, a.journal.resolve().parent)
                if checkpoint["status"] != "erfüllt":
                    cli.error("Produktionsauftrag noch offen: " + json.dumps(checkpoint, ensure_ascii=False))
            rows = [
                json.loads(raw)
                for (raw,) in db.execute("select payload from events where action='runde' order by seq")
            ]
            if not rows and plan is None:
                cli.error("Mindestens eine belegte Entscheidung wird benötigt.")
            if any(row["offen"] for row in rows) and not a.restpunkte:
                cli.error("Die Behandlung der offenen Befunde angeben.")
            for row in rows:
                for item in row["belege"]:
                    if digest(a.journal.resolve().parent / item["datei"]) != item["sha256"]:
                        cli.error("Rundenbeleg hat sich geändert: " + item["datei"])
            files = []
            for p in a.dateien:
                if p.stat().st_size == 0:
                    cli.error("Leere Datei: " + str(p))
                item = dict(datei=p.name, bytes=p.stat().st_size, sha256=digest(p))
                if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    with Image.open(p) as im:
                        w, h = im.size
                        if im.getexif().get(34853):
                            cli.error("GPS-Metadaten enthalten: " + str(p))
                        if not {"frei": True, "hoch": h > w, "quer": w > h, "quadrat": w == h}[a.format]:
                            cli.error("Bildformat passt nicht: " + str(p))
                        item["groesse"] = [w, h]
                        im.verify()
                if p.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"):
                    import re, subprocess
                    from filmpruefung import streams
                    from studio import ffmpeg

                    item["medien"] = streams(p)
                    w, h = item["medien"]["bildgroesse"]
                    if not {"frei": True, "hoch": h > w, "quer": w > h, "quadrat": w == h}[a.format]:
                        cli.error("Videoformat passt nicht: " + str(p))
                    header = subprocess.run(
                        [ffmpeg(), "-hide_banner", "-i", str(p)],
                        capture_output=True,
                        encoding="utf8",
                        errors="replace",
                    ).stderr
                    if re.search(
                        r"(?im)^\s*(?:location(?:-[a-z]+)?|com\.apple\.quicktime\.location[^:]*|gps[^:]*)\s*:",
                        header,
                    ):
                        cli.error("Standort-Metadaten im Video: " + str(p))
                files.append(item)
            data = dict(
                dateien=files, datenschutz="manuell bestätigt", bildformat=a.format, restpunkte=a.restpunkte
            )
            if plan is not None:
                data.update(look=plan["look"], keeper=checkpoint["keeper"], deklaration=plan["auftrag_sha256"])
        db.execute(
            "insert into events(time,action,payload) values(?,?,?)",
            (now, a.action, json.dumps(data, ensure_ascii=False)),
        )
        print(a.action, json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
