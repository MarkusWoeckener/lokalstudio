"""Capture the local player's game viewport while replaying a route in a saved Unreal map."""
import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import tempfile

from studio import digest, new_path
from unreal_render import private_run


def vector(value, length):
    return (isinstance(value, list) and len(value) == length and
            all(type(x) in (int, float) and math.isfinite(x) for x in value))


def read_route(path):
    route = json.loads(path.read_text("utf-8-sig"))
    if not re.fullmatch(r"/Game/(?:\w+/)*\w+", route["map"]):
        raise ValueError("Use the saved map package path under /Game.")
    if not vector(route["start"], 3) or not vector(route["look"], 2):
        raise ValueError("Supply a start position [X,Y,Z] and view [pitch,yaw].")
    if type(route["fps"]) is not int or not 1 <= route["fps"] <= 240 or not route["legs"]:
        raise ValueError("Supply a capture rate (1–240 fps) and at least one route leg.")
    for leg in route["legs"]:
        if (type(leg["frames"]) is not int or leg["frames"] < 1 or
                not vector(leg["move"], 3) or math.hypot(*leg["move"]) > 1.000001 or
                not vector(leg["look"], 2)):
            raise ValueError("Each leg needs positive frames, world movement of length 0–1, and a view.")
    return route


def capture(args):
    route = read_route(args.route)
    project = args.project.resolve(strict=True)
    map_file = project.parent / "Content" / (route["map"].removeprefix("/Game/") + ".umap")
    map_hash = digest(map_file)
    dest = new_path(args.output)
    dest.mkdir()
    record = dict(route=route, map_sha256=map_hash, revision=args.revision,
                  size=[args.width, args.height])
    (dest / "request.json").write_text(json.dumps(record, indent=2), "utf8")
    total = 1 + sum(leg["frames"] for leg in route["legs"])
    with tempfile.TemporaryDirectory() as tmp:
        bootstrap = Path(tmp)
        shutil.copyfile(Path(__file__).with_name("unreal_route_player.py"), bootstrap / "route_player.py")
        (bootstrap / "init_unreal.py").write_text("import route_player\nroute_player.start()\n", "utf8")
        os.environ["UE_PYTHONPATH"] = os.pathsep.join(filter(None, [tmp, os.getenv("UE_PYTHONPATH")]))
        os.environ["LOKALSTUDIO_ROUTE_OUTPUT"] = str(dest)
        flags = [route["map"], "-game", "-RenderOffscreen", "-windowed", "-ForceRes",
                 f"-ResX={args.width}", f"-ResY={args.height}", "-ForceEnablePython",
                 "-deterministic", f"-fps={route['fps']}", f"-seconds={math.ceil(total/route['fps']) + 30}"]
        code = private_run(args.editor.resolve(), flags, project, dest / "game.log")
    if code or not (dest / "frames.json").exists() or digest(map_file) != map_hash:
        raise RuntimeError(f"Gameplay capture incomplete. See {dest / 'game.log'}")
    frames = json.loads((dest / "frames.json").read_text("utf8"))
    if len(frames) != total:
        raise ValueError("Incomplete frame sequence.")
    from PIL import Image
    for frame in frames:
        image = dest / frame["image"]
        with Image.open(image) as png:
            if list(png.size) != record["size"]:
                raise ValueError(f"Unexpected viewport size in {image}")
            png.verify()
        frame["sha256"] = digest(image)
    (dest / "capture.json").write_text(json.dumps(dict(**record, frames=frames), indent=2), "utf8", newline="\n")
    (dest / "frames.json").unlink()
    print(dest / "capture.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("route", type=Path)
    parser.add_argument("output")
    parser.add_argument("--editor", type=Path, required=True)
    parser.add_argument("--revision", required=True, help="Tested project revision, including its assets.")
    parser.add_argument("--width", type=int, default=640)
    parser.add_argument("--height", type=int, default=360)
    capture(parser.parse_args())
