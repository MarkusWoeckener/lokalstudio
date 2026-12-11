"""Reports are written in English and earlier German reports remain readable."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from PIL import Image

SCRIPTS = Path(__file__).resolve().parents[1] / "lokalstudio/scripts"
sys.path.insert(0, str(SCRIPTS))

from acceptance import packets, resolve, views
from review_rounds import compare
from plan_fields import plan_fields

GERMAN_VALUES = {"erfüllt", "verfehlt", "Nachprüfung", "Konsens", "gering", "erheblich", "kritisch",
                 "gleichwertig", "unentscheidbar", "Pixelmessung"}


def strings(value):
    if isinstance(value, dict):
        for key, item in value.items():
            yield key
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)
    elif isinstance(value, str):
        yield value


def save(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class PanelReportTest(unittest.TestCase):
    criterion = "Grid visible"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name, shade in (("ref.png", 40), ("a.png", 60), ("b.png", 200)):
            Image.new("RGB", (8, 8), (shade,) * 3).save(self.root / name)
        save(self.root / "plan.json", {
            "reference": "ref.png", "candidates": {"Draft": "a.png", "Fix": "b.png"},
            "reviewers": ["Shape", "Detail"], "criteria": [self.criterion],
            "panel_rules": {self.criterion: {"minimum": 2, "severity": "critical"}}})

    def round(self, folder, scores, *, legacy=False):
        """Prepare a panel round and fill each form as the reviewers would."""
        packets(self.root / "plan.json", self.root / folder, panel=True)
        round_dir = self.root / folder
        mapping_file = round_dir / "private-mapping.json"
        mapping = load(mapping_file)
        for packet, entry in mapping["reviewers"].items():
            form = round_dir / packet / "verdict.json"
            data = load(form)
            ratings = [dict(code=code, score=scores[candidate], evidence=f"{candidate} grid")
                       for code, candidate in entry["codes"].items()]
            data["observations"][0].update(preferred="equivalent", severity="significant",
                                           evidence="Both show the seat.", reference_description="A grid.",
                                           ratings=ratings)
            if legacy:
                # Earlier rounds used German keys, values and file names.
                data = plan_fields(data, "verdict")
                form.unlink()
                form = form.with_name("urteil.json")
                (round_dir / packet / "reference.png").rename(round_dir / packet / "Vorlage.png")
                entry["sha256"]["Vorlage.png"] = entry["sha256"].pop("reference.png")
            save(form, data)
        if legacy:
            del mapping["verdict_file"]
            mapping_file.unlink()
            save(round_dir / "zuordnung-privat.json", plan_fields(mapping, "panel_report"))
        resolve(round_dir, self.root / f"{folder}.json")
        report = load(self.root / f"{folder}.json")
        report["model"] = "local-model"
        return report

    def test_new_and_legacy_rounds_give_the_same_english_report(self):
        english = self.round("new", {"Draft": 1, "Fix": 3})
        legacy = self.round("old", {"Draft": 1, "Fix": 3}, legacy=True)
        mapping = load(self.root / "old" / "zuordnung-privat.json")
        self.assertIn("quellen", mapping)
        self.assertEqual(mapping["panelregeln"][self.criterion]["schweregrad"], "kritisch")
        for report in (english, legacy):
            with self.subTest(report=report is legacy):
                self.assertFalse(GERMAN_VALUES & set(strings(report)))
                self.assertEqual(report["criteria"][0]["state"], "consensus")
                self.assertEqual(report["criteria"][0]["observations"][0]["preferred"], "equivalent")
                self.assertEqual(report["candidates"]["Draft"]["status"], "failed")
                self.assertEqual(report["candidates"]["Fix"]["criteria"][self.criterion],
                                 {"status": "passed", "minimum": 2, "scores": [3, 3]})
                self.assertEqual(report["panel_rules"][self.criterion]["severity"], "critical")
                self.assertEqual(set(report["sources"]), {"reference", "Draft", "Fix"})
        self.assertEqual(english["candidates"], legacy["candidates"])

    def test_review_rounds_read_english_and_legacy_panel_reports(self):
        report = self.round("new", {"Draft": 1, "Fix": 3})
        save(self.root / "en.json", report)
        save(self.root / "de.json", plan_fields(report, "panel_report"))
        german = load(self.root / "de.json")
        self.assertEqual(german["kandidaten"]["Draft"]["kriterien"][self.criterion]["status"], "verfehlt")
        self.assertEqual(german["criteria"][0]["observations"][0]["bewertungen"]["Fix"]["wert"], 3)
        outcomes = []
        for name in ("en.json", "de.json"):
            plan = plan_fields({"runden": [{"bericht": name, "kandidat": "Draft"}]}, "rounds", english=True)
            result = compare(self.root, plan)
            self.assertFalse(GERMAN_VALUES & set(strings(result)))
            row = result["rounds"][0]
            self.assertEqual(row["criteria"][self.criterion]["status"], "failed")
            self.assertEqual(row["criteria"][self.criterion]["severity"], "critical")
            self.assertEqual(row["next_features"], [self.criterion])
            outcomes.append((result["decision"], row["mean_score"]))
        self.assertEqual(outcomes, [("prioritized_correction", 1)] * 2)

    def test_calibration_accepts_english_and_legacy_expectations(self):
        report = self.round("new", {"Draft": 1, "Fix": 3})
        save(self.root / "control.json", report)
        save(self.root / "subject.json", {**report, "sources": {**report["sources"],
             "Draft": {**report["sources"]["Draft"], "sha256": "0" * 64}}})
        for passed, failed in (("passed", "failed"), ("met", "missed"), ("erfüllt", "verfehlt")):
            with self.subTest(passed=passed):
                plan = plan_fields({"rounds": [{"report": "subject.json", "candidate": "Draft"}],
                    "calibration": [
                        {"report": "control.json", "candidate": "Fix", "expected": {self.criterion: passed}},
                        {"report": "control.json", "candidate": "Draft", "expected": {self.criterion: failed}}]},
                    "rounds", english=True)
                result = compare(self.root, plan)
                self.assertTrue(result["calibration_passed"])
                self.assertEqual([r["expected"] for c in result["calibration"] for r in c["results"]],
                                 ["passed", "failed"])


class ViewReportTest(unittest.TestCase):
    def test_view_report_uses_english_states_and_reads_legacy_cameras(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new("RGB", (20, 10), "white").save(root / "photo.png")
            Image.new("RGB", (20, 10), "gray").save(root / "render.png")
            # A camera result written before checksums were recorded.
            save(root / "camera.json", {"quelle_foto": "photo.png", "bildgroesse": [20, 10],
                 "brennweite_an_suchgrenze": False,
                 "points": [{"name": "tip", "role": "check", "px": [3, 4], "projiziert_px": [3, 5]}]})
            save(root / "register.json", {"required": ["Front", "Side"], "views": [
                {"name": "Front", "photo": "photo.png", "render": "render.png", "camera": "camera.json",
                 "maximum_rms_px": 2, "observations": []},
                {"name": "Side", "photo": "photo.png", "render": "render.png", "observations": []}]})
            views(root / "register.json", root / "views.json")
            report = load(root / "views.json")
            front, side = report["views"]
            self.assertEqual(front["state"], "within_pixel_limit")
            self.assertEqual(front["camera_evidence"],
                             {"photo": "legacy_without_checksum", "render": "legacy_without_checksum"})
            self.assertEqual(side["state"], "visual_comparison")
            self.assertFalse(report["binding_passed"])


class CgiReportTest(unittest.TestCase):
    def test_indicator_report_uses_english_keys_for_english_and_legacy_plans(self):
        rule = {"name": "Flat", "indicator": {"measurements": [{"metric": "contrast", "range": [0, 1]}]},
                "replacement": {"measurements": [{"metric": "brightness", "range": [0, 255]}]}}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            Image.new("RGB", (16, 16), "gray").save(root / "frame.png")
            for name, plan in (("en", {"rules": [rule]}), ("de", plan_fields({"rules": [rule]}, "indicators"))):
                with self.subTest(plan=name):
                    save(root / f"{name}.json", plan)
                    subprocess.run([sys.executable, SCRIPTS / "cgi_review.py", "frame.png", f"{name}.json",
                                    f"out-{name}"], cwd=root, check=True, capture_output=True)
                    report = load(root / f"out-{name}" / "findings.json")
                    self.assertFalse(report["passed"])
                    self.assertEqual(report["count_by_status"], {"indicator_found": 1})
                    self.assertEqual(report["rules"], [rule])
                    decision = report["frames"][0]["rules"][0]
                    self.assertEqual(decision["status"], "indicator_found")
                    self.assertEqual(decision["indicator"]["measurements"][0]["metric"], "contrast")
                    self.assertEqual(report["hit_windows"][0]["rule"], "Flat")


class OutputNameTest(unittest.TestCase):
    def test_sound_search_finds_new_and_legacy_source_records(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder, record in (("new", "source.json"), ("old", "quelle.json")):
                (root / folder).mkdir()
                save(root / folder / record, {"titel": f"Door {folder}", "datei": "door.wav"})
            result = subprocess.run([sys.executable, SCRIPTS / "audio_workshop.py", "search", str(root), "door"],
                                    check=True, capture_output=True, encoding="utf-8")
            self.assertEqual(sorted(Path(line).parent.name for line in result.stdout.splitlines()), ["new", "old"])

    def test_render_jobs_read_legacy_german_folders(self):
        from render_job import frames_dir, framefile, scene_file
        with tempfile.TemporaryDirectory() as directory:
            job = Path(directory)
            self.assertEqual(framefile(job, 3), job / "images/frame-000003.png")
            self.assertEqual(scene_file(job), job / "scene.blend")
            (job / "bilder").mkdir()
            (job / "szene.blend").write_bytes(b"")
            self.assertEqual(frames_dir(job), job / "bilder")
            self.assertEqual(scene_file(job), job / "szene.blend")

    def test_view_records_fall_back_to_the_legacy_name(self):
        from studio import legacy_name
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self.assertEqual(legacy_name(root / "views.json", "ansichten.json"), root / "views.json")
            (root / "ansichten.json").write_text("{}")
            self.assertEqual(legacy_name(root / "views.json", "ansichten.json"), root / "ansichten.json")
            (root / "views.json").write_text("{}")
            self.assertEqual(legacy_name(root / "views.json", "ansichten.json"), root / "views.json")


if __name__ == "__main__":
    unittest.main()
