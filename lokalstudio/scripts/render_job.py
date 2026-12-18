"""Portable Blender frame jobs. Each worker owns a revocable frame lease."""

from cli_help import ArgumentParser
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import queue
import sqlite3
import statistics
import subprocess
import tempfile
from threading import Thread
import time
import uuid
from PIL import Image
from render_provenance import sequence_report
from blender_launch import blender, threads
from studio import DEVICES, HERE, crashed, legacy_name, new_path, processor_after_crash, run_blender

READY = "LOKALSTUDIO-FRAME-READY "  # Printed by render_frames.py --serve.


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def create(a):
    job = new_path(a.job)
    if a.von > a.bis or not 1 <= a.skala <= 100:
        raise ValueError("Invalid frame range or scale.")
    with tempfile.TemporaryDirectory(dir=job.parent) as tmp:
        stage = Path(tmp) / "auftrag"
        stage.mkdir()
        run_blender("production_blender.py", ["packen", stage], a.szene)
        (stage / "images").mkdir()
        info = json.loads((stage / "report.json").read_text("utf8"))
        config = dict(
            szene_sha256=sha(stage / "scene.blend"), skala=a.skala, blender=info["blender"], fps=info["fps"]
        )
        with sqlite3.connect(stage / "job.db") as db:
            db.execute("create table config (json text not null)")
            db.execute("insert into config values (?)", (json.dumps(config),))
            db.execute(
                "create table frames (n integer primary key, token text, deadline real, hash text, sec real, worker text, attempts integer default 0, bereit real, wartezeit real, renderzeit real)"
            )
            ready = time.time()
            db.executemany("insert into frames(n,bereit) values (?,?)", ((n,ready) for n in range(a.von, a.bis + 1)))
        db.close()
        stage.rename(job)


def scene_file(job):
    return legacy_name(job / "scene.blend", "szene.blend")


def frames_dir(job):
    """Frame folder of the job; jobs created before the English names use bilder/."""
    return legacy_name(job / "images", "bilder")


def framefile(job, n):
    return frames_dir(job) / f"frame-{n:06}.png"


def publish_sequence(db, job, config):
    """Publish the normal Blender manifest only when every leased result is committed."""
    manifest = frames_dir(job) / "frames.json"
    with db:
        db.execute("begin immediate")
        if db.execute("select 1 from frames where hash is null or evidence is null limit 1").fetchone():
            return
        records = [json.loads(row[0]) for row in db.execute("select evidence from frames order by n")]
        report = sequence_report(scene_file(job), records, config["fps"], config["blender"])
        with tempfile.TemporaryDirectory(dir=manifest.parent) as tmp:
            staged = Path(tmp) / manifest.name
            staged.write_text(json.dumps(report, indent=2), encoding="utf-8")
            os.replace(staged, manifest)


def inspect(db, job):
    bad = []
    rows = db.execute("select n, hash, sec from frames order by n").fetchall()
    for n, h, _ in rows:
        if h and (not framefile(job, n).is_file() or sha(framefile(job, n)) != h):
            bad.append(n)
    good = [s for n, h, s in rows if h and n not in bad]
    todo = len(rows) - len(good)
    times = []
    if "renderzeit" in {r[1] for r in db.execute("pragma table_info(frames)")}:
        times = [dict(bild=n, wartezeit_s=wait, renderzeit_s=render) for n,wait,render in
                 db.execute("select n,wartezeit,renderzeit from frames where hash is not null and renderzeit is not null order by n")
                 if n not in bad]
    return dict(
        gesamt=len(rows),
        fertig=len(good),
        beschaedigt=bad,
        offen=todo,
        bildzeiten=times,
        median_s=statistics.median(good) if good else None,
        p95_s=sorted(good)[math.ceil(0.95 * len(good)) - 1] if good else None,
        schaetzung_rest_arbeitersekunden=round(statistics.mean(good) * todo, 2) if good else None,
    )


class Renderer:
    """Keep one Blender with the loaded scene alive and ask it for one frame at a time."""

    def __init__(self, scene, scale, images):
        self.command = [blender(), "-b", "--factory-startup", "--disable-autoexec", "-t", str(threads()),
                        str(scene), "--python-exit-code", "1", "--python", str(HERE / "render_frames.py"),
                        "--", "--scale", str(scale), "--serve", str(images)]
        self.environment = dict(os.environ)
        self.process = None

    def start(self):
        self.lines = queue.Queue()
        self.process = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        encoding="utf-8", errors="replace", env=self.environment)
        Thread(target=self.read, args=(self.process.stdout, self.lines), daemon=True).start()

    @staticmethod
    def read(stream, lines):
        for line in stream:
            lines.put(line)
        lines.put(None)

    def render(self, frame, folder, share, renew):
        if self.process is None:
            self.start()
        try:
            self.process.stdin.write(json.dumps(dict(frame=frame, folder=str(folder), threads=share)) + "\n")
            self.process.stdin.flush()
        except OSError:
            pass  # Blender has ended. Its output and exit code follow below.
        renewed = time.monotonic()
        while True:
            try:
                line = self.lines.get(timeout=20)
            except queue.Empty:
                line = ""
            if time.monotonic() - renewed >= 20:
                renew()
                renewed = time.monotonic()
            if line is None:
                code = self.process.wait()
                self.process = None
                if not crashed(code) or self.environment.get("LOKALSTUDIO_DEVICE", "").lower() == "cpu":
                    raise RuntimeError(f"Blender failed at frame {frame}.")
                print(f"Blender crashed at frame {frame}. Continuing on the processor.", flush=True)
                self.environment.update(processor_after_crash(code))
                return self.render(frame, folder, share, renew)
            if line.startswith(READY):
                return
            if line.strip():
                print(line, end="", flush=True)

    def close(self, stop=False):
        if self.process is None:
            return
        if stop:
            self.process.kill()
        with contextlib.suppress(OSError):
            self.process.stdin.close()
        self.process.wait()


def work(db, job, config, a):
    todo = inspect(db, job)["offen"]
    renderer = Renderer(scene_file(job), config["skala"], todo if a.max is None else min(todo, a.max))
    try:
        claim_frames(db, job, config, a, renderer)
    except BaseException:
        renderer.close(stop=True)
        raise
    renderer.close()
    publish_sequence(db, job, config)


def claim_frames(db, job, config, a, renderer):
    bad = inspect(db, job)["beschaedigt"]
    with db:
        db.execute("begin immediate")
        for n in bad:
            row = db.execute("select hash from frames where n=?", (n,)).fetchone()
            if row[0] and (not framefile(job, n).is_file() or sha(framefile(job, n)) != row[0]):
                (frames_dir(job) / "frames.json").unlink(missing_ok=True)
                db.execute("update frames set hash=null, evidence=null, sec=null, bereit=?, wartezeit=null, renderzeit=null where n=?", (time.time(),n))
    count = 0
    while a.max is None or count < a.max:
        token = uuid.uuid4().hex
        with db:
            db.execute("begin immediate")
            row = db.execute(
                "select n,bereit from frames where hash is null and (token is null or deadline<?) order by n limit 1",
                (time.time(),),
            ).fetchone()
            if row is None:
                break
            n = row[0]
            waited = max(0,time.time()-row[1]) if row[1] is not None else None
            db.execute(
                "update frames set token=?,deadline=?,worker=?,attempts=attempts+1 where n=?",
                (token, time.time() + 120, a.name, n),
            )
            # Every live lease is one Blender process on this machine, including this one.
            active = db.execute("select count(*) from frames where deadline>?", (time.time(),)).fetchone()[0]

        def renew():
            with db:
                if not db.execute("update frames set deadline=? where n=? and token=?",
                                  (time.time() + 120, n, token)).rowcount:
                    raise RuntimeError("The job was reassigned.")

        try:
            start = time.perf_counter()
            with tempfile.TemporaryDirectory(dir=job) as tmp:
                renderer.render(n, tmp, threads(active), renew)
                source = Path(tmp) / framefile(job, n).name
                actual = json.loads((Path(tmp) / "frames.json").read_text("utf8"))
                if actual["blender"] != config["blender"]:
                    raise ValueError("Blender version differs from the render job.")
                with Image.open(source) as im:
                    im.verify()
                fingerprint = sha(source)
                record, = actual["bildbelege"]
                if (record["file"] != source.name or record["frame"] != n or record["sha256"] != fingerprint
                        or record["source_sha256"] != config["szene_sha256"]):
                    raise ValueError(f"Render evidence does not match frame {n} of this job.")
                with db:
                    db.execute("begin immediate")
                    if not db.execute(
                        "update frames set hash=?, evidence=?, sec=?, wartezeit=?, renderzeit=?, token=null, deadline=null where n=? and token=?",
                        (fingerprint, json.dumps(record), time.perf_counter() - start, waited, actual["total_render_seconds"], n, token),
                    ).rowcount:
                        raise RuntimeError("Frame lease expired.")
                    os.replace(source, framefile(job, n))
                count += 1
        finally:
            with db:
                db.execute("update frames set token=null,deadline=null where n=? and token=?", (n, token))


def main():
    p = ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    c = sub.add_parser("new", aliases=["neu"])
    c.set_defaults(action="neu")
    c.add_argument("szene", metavar="scene", type=Path)
    c.add_argument("job", type=Path)
    c.add_argument("--start", "--von", dest="von", type=int, required=True)
    c.add_argument("--end", "--bis", dest="bis", type=int, required=True)
    c.add_argument("--scale", "--skala", dest="skala", type=int, default=100)
    for k in ["arbeiter", "status", "ersetzen"]:
        name = {"arbeiter": "worker", "ersetzen": "replace"}.get(k, k)
        cmd = sub.add_parser(name, aliases=[k] if name != k else [])
        cmd.set_defaults(action=k)
        cmd.add_argument("job", type=Path)
        if k == "arbeiter":
            cmd.add_argument("--max", type=int)
            cmd.add_argument("--device", choices=DEVICES, help="Render device (default: auto)")
            cmd.add_argument("--name", default=f"{os.getpid()}")
        if k == "ersetzen":
            cmd.add_argument("--start", "--von", dest="von", type=int, required=True)
            cmd.add_argument("--end", "--bis", dest="bis", type=int, required=True)
    a = p.parse_args()
    if a.action == "arbeiter" and a.max is not None and a.max < 1:
        p.error("--max must be positive")
    if a.action == "neu":
        return create(a)
    job = a.job.resolve(strict=True)
    db = sqlite3.connect(legacy_name(job / "job.db", "auftrag.db").as_uri() + "?mode=rw", uri=True, timeout=45)
    config = json.loads(db.execute("select json from config").fetchone()[0])
    if sha(scene_file(job)) != config["szene_sha256"]:
        raise ValueError("Scene checksum mismatch.")
    if a.action in ("arbeiter", "ersetzen"):
        with db:
            db.execute("begin immediate")
            columns = {r[1] for r in db.execute("pragma table_info(frames)")}
            for name in ("bereit","wartezeit","renderzeit"):
                if name not in columns:
                    db.execute(f"alter table frames add column {name} real")
            if "evidence" not in columns:
                db.execute("alter table frames add column evidence text")
            if a.action == "arbeiter":
                # A legacy PNG has no scene/visibility evidence. Re-render it on resume.
                db.execute("update frames set hash=null, sec=null, bereit=?, wartezeit=null, renderzeit=null "
                           "where hash is not null and evidence is null", (time.time(),))
    if a.action == "ersetzen":
        with db:
            db.execute("begin immediate")
            if (
                a.von > a.bis
                or db.execute(
                    "select count(*) from frames where n between ? and ?", (a.von, a.bis)
                ).fetchone()[0]
                != a.bis - a.von + 1
            ):
                raise ValueError("Frame range is outside the job.")
            if db.execute(
                "select 1 from frames where n between ? and ? and deadline>?", (a.von, a.bis, time.time())
            ).fetchone():
                raise ValueError("Frame range is already being processed.")
            (frames_dir(job) / "frames.json").unlink(missing_ok=True)
            db.execute(
                "update frames set hash=null, evidence=null, sec=null, token=null,deadline=null, bereit=?, wartezeit=null, renderzeit=null where n between ? and ?",
                (time.time(),a.von, a.bis),
            )
    elif a.action == "arbeiter":
        if a.device:
            os.environ["LOKALSTUDIO_DEVICE"] = a.device
        work(db, job, config, a)
    result = inspect(db, job)
    print(json.dumps(result, ensure_ascii=False))
    if a.action == "status" and result["beschaedigt"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
