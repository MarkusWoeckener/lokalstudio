"""Regression tests through the public film journal and cut commands."""

import hashlib
import json
import os
from pathlib import Path
import shutil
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
        return self.cli("filmjournal.py", "film.db", *args, error=error)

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
        self.assertEqual(delivery["dateien"][0]["groesse"], [24, 18])
        self.assertEqual(delivery["dateien"][0]["sha256"], hashlib.sha256(source.read_bytes()).hexdigest())
        self.assertEqual(delivery["pruefung"], "dateipruefung")

        gps = Image.Exif()
        gps[34853] = {1: "N"}
        image.save(self.root / "gps.png", exif=gps)
        self.handoff("gps.png", error="GPS metadata found")

        damaged = bytearray(source.read_bytes())
        damaged[damaged.index(b"IDAT") + 4] ^= 1
        (self.root / "damaged.png").write_bytes(damaged)
        self.handoff("damaged.png", error="Invalid image")
        self.assertEqual(self.journal("stand").count(" uebergabe "), 1)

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
            self.assertEqual(delivery["pruefung"], "belegte_quellen")
            self.assertEqual(delivery["dateien"][0]["bildquellen"][0]["shot"], "shape")

        self.handoff("black.jpg", error="does not match an accepted source image")
        self.assertEqual(self.journal("stand").count(" uebergabe "), 2)
        technical = self.handoff("black.jpg", "--nur-dateipruefung")
        self.assertEqual(technical["pruefung"], "dateipruefung")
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
        report = self.root / "reviewed.mp4.schnitt.json"
        self.assertTrue(report.is_file())
        delivery = self.handoff("reviewed.mp4")
        self.assertEqual(delivery["pruefung"], "belegte_quellen")
        movie = delivery["dateien"][0]
        self.assertTrue(movie["medien"]["ton"])
        self.assertEqual(movie["bildquellen"][0]["shot"], "shape")
        self.assertEqual(movie["bildquellen"][0]["exportframe"], 1)
        self.assertEqual(movie["schnittbericht"]["sha256"], hashlib.sha256(report.read_bytes()).hexdigest())

        cut("mixed.mp4", (1, 2), (2, 2))
        self.handoff("mixed.mp4", error="cut segment 2 has no accepted source image")
        mixed_report = self.root / "mixed.mp4.schnitt.json"
        relabelled = json.loads(mixed_report.read_bytes())
        relabelled["abschnitte"][1] = relabelled["abschnitte"][0][:1]
        mixed_report.write_text(json.dumps(relabelled), encoding="utf-8")
        self.handoff("mixed.mp4", error="source list checksum does not match")
        shutil.copyfile(self.root / "mixed.mp4", self.root / "reviewed.mp4")
        self.handoff("reviewed.mp4", error="export checksum")
        self.assertEqual(self.journal("stand").count(" uebergabe "), 1)
        technical = self.handoff("mixed.mp4", "--nur-dateipruefung")
        self.assertEqual(technical["pruefung"], "dateipruefung")
        self.assertNotIn("bildquellen", technical["dateien"][0])


if __name__ == "__main__":
    unittest.main()
