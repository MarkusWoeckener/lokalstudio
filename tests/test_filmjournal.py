"""Regression tests through the public film journal and cut commands."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import wave

from PIL import Image


SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio" / "scripts"


class FilmjournalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli(self, script, *args, error=None):
        result = subprocess.run(
            [sys.executable, str(SCRIPTS / script), *args],
            cwd=self.root,
            capture_output=True,
            encoding="utf-8",
            env={**os.environ, "PYTHONUTF8": "1"},
        )
        if error is not None:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return result.stdout

    def journal(self, *args, error=None):
        return self.cli("film_journal.py", "film.db", *args, error=error)

    def handoff(self, file, *options, error=None):
        output = self.journal("uebergabe", file, "--datenschutz-geprueft", *options, error=error)
        if error is None:
            return json.loads(output.removeprefix("uebergabe "))

    def test_png_handoff_after_decision(self):
        source = self.root / "source.png"
        image = Image.new("RGB", (24, 18), "white")
        image.save(source)
        self.journal("start", "--ziel", "Readable shape")
        self.journal(
            "runde", "--frage", "Shape?", "--variante", "White", "--befund", "Visible",
            "--entscheidung", "Use white", "--beleg", source.name,
        )
        delivery = self.handoff(source.name, "--format", "quer")
        self.assertEqual(delivery["files"][0]["size"], [24, 18])
        self.assertEqual(delivery["files"][0]["sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual(delivery["check"], "file_check")

        gps = Image.Exif()
        gps[34853] = {1: "N"}
        image.save(self.root / "gps.png", exif=gps)
        self.handoff("gps.png", error="GPS metadata found")

        damaged = bytearray(source.read_bytes())
        damaged[damaged.index(b"IDAT") + 4] ^= 1
        (self.root / "damaged.png").write_bytes(damaged)
        self.handoff("damaged.png", error="Invalid image")
        self.assertEqual(self.journal("stand").count(" uebergabe "), 1)

    def test_handoff_reads_rounds_recorded_with_german_keys(self):
        source = self.root / "source.png"
        Image.new("RGB", (24, 18), "white").save(source)
        self.journal("start", "--goal", "Readable shape")
        legacy = dict(frage="Shape?", variante="White", befund="Visible", entscheidung="Use white",
                      offen="Edge still soft", feedback="",
                      belege=[dict(datei=source.name, sha256=hashlib.sha256(source.read_bytes()).hexdigest())])
        with sqlite3.connect(self.root / "film.db") as db:
            db.execute("insert into events(time,action,payload) values('2026-01-01','runde',?)",
                       (json.dumps(legacy),))
        self.handoff(source.name, error="Describe how the open findings were addressed")
        delivery = self.handoff(source.name, "--remaining-issues", "Accepted the soft edge")
        self.assertEqual(delivery["privacy"], "confirmed_by_person")
        self.assertEqual(delivery["image_format"], "any")
        self.assertEqual(delivery["remaining_issues"], "Accepted the soft edge")
        Image.new("RGB", (24, 18), "black").save(source)
        self.handoff(source.name, "--remaining-issues", "x", error="Review evidence changed: source.png")

    def accept_white(self, source):
        Image.new("RGB", (24, 24), "white").save(self.root / source)
        plan = dict(
            produkt="blenderfilm", ziel="Bright image", look="Daylight", rundenbudget=3,
            shots=[dict(id="shape", risiko=1, frage="Bright?", grenzen={"helligkeit": [245, 255]})],
        )
        (self.root / "brief.json").write_text(json.dumps(plan), encoding="utf-8")
        self.journal("start", "--auftrag", "brief.json")
        self.journal("probe", "shape", source)

    def test_reviewed_still_matches_keeper_bytes(self):
        self.accept_white("white.jpg")
        shutil.copyfile(self.root / "white.jpg", self.root / "copy.jpg")
        Image.new("RGB", (24, 24), "black").save(self.root / "black.jpg")

        for file in ("white.jpg", "copy.jpg"):
            delivery = self.handoff(file, "--format", "quadrat")
            self.assertEqual(delivery["check"], "verified_sources")
            self.assertEqual(delivery["files"][0]["image_sources"][0]["shot"], "shape")

        self.handoff("black.jpg", error="does not match an accepted source image")
        self.assertEqual(self.journal("stand").count(" uebergabe "), 2)
        technical = self.handoff("black.jpg", "--nur-dateipruefung")
        self.assertEqual(technical["check"], "file_check")
        self.assertNotIn("keeper", technical)

    @unittest.skipUnless(os.environ.get("LOKALSTUDIO_FFMPEG") or shutil.which("ffmpeg"), "FFmpeg needed")
    def test_reviewed_film_matches_export_and_sources(self):
        self.accept_white("frame-1.png")
        Image.new("RGB", (24, 24), "black").save(self.root / "frame-2.png")
        with wave.open(str(self.root / "sound.wav"), "wb") as audio:
            audio.setnchannels(1)
            audio.setsampwidth(2)
            audio.setframerate(48000)
            audio.writeframes(bytes(9600))

        def cut(name, *ranges):
            shots = [dict(frames=".", pattern="frame-{frame}.png", start=start, end=end)
                     for start, end in ranges]
            plan = dict(fps=29.97, shots=shots, audio=[dict(file="sound.wav", pan=0.2)])
            (self.root / "cut.json").write_text(json.dumps(plan), encoding="utf-8")
            self.cli("studio.py", "cut", "cut.json", name)

        cut("reviewed.mp4", (1, 2))
        report = self.root / "reviewed.mp4.cut.json"
        self.assertTrue(report.is_file())
        delivery = self.handoff("reviewed.mp4")
        self.assertEqual(delivery["check"], "verified_sources")
        movie = delivery["files"][0]
        self.assertTrue(movie["media"]["audio"])
        self.assertEqual(movie["image_sources"][0]["shot"], "shape")
        self.assertEqual(movie["image_sources"][0]["export_frame"], 1)
        self.assertEqual(movie["cut_report"]["sha256"], hashlib.sha256(report.read_bytes()).hexdigest())
        # Films exported by earlier versions keep their cut report as FILM.schnitt.json.
        legacy = report.rename(self.root / "reviewed.mp4.schnitt.json")
        self.assertEqual(self.handoff("reviewed.mp4")["files"][0]["cut_report"]["file"], legacy.name)
        legacy.rename(report)

        cut("mixed.mp4", (1, 2), (2, 2))
        self.handoff("mixed.mp4", error="cut segment 2 has no accepted source image")
        mixed_report = self.root / "mixed.mp4.cut.json"
        relabelled = json.loads(mixed_report.read_bytes())
        relabelled["abschnitte"][1] = relabelled["abschnitte"][0][:1]
        mixed_report.write_text(json.dumps(relabelled), encoding="utf-8")
        self.handoff("mixed.mp4", error="source list checksum does not match")
        shutil.copyfile(self.root / "mixed.mp4", self.root / "reviewed.mp4")
        self.handoff("reviewed.mp4", error="export checksum")
        self.assertEqual(self.journal("stand").count(" uebergabe "), 2)
        technical = self.handoff("mixed.mp4", "--nur-dateipruefung")
        self.assertEqual(technical["check"], "file_check")
        self.assertNotIn("image_sources", technical["files"][0])


if __name__ == "__main__":
    unittest.main()
