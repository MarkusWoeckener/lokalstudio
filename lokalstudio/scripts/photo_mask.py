"""Render the visible outlines of named Blender objects using the scene camera."""

from cli_help import ArgumentParser
import json
import tempfile
from pathlib import Path

from PIL import Image
from studio import digest, new_path, run_blender


def main():
    args = ArgumentParser(description=__doc__)
    args.add_argument("szene", metavar="scene", type=Path)
    args.add_argument("ziel", metavar="destination")
    args.add_argument("--object", "--objekt", dest="objekt", action="append", required=True)
    args.add_argument("--camera", "--kamera", dest="kamera")
    args.add_argument("--plane", "--ebene", dest="ebene", help="Render view layer")
    args.add_argument("--frame", type=int)
    args.add_argument("--factor", "--faktor", dest="faktor", type=int, choices=range(1, 5), default=1)
    a = args.parse_args()
    target = new_path(a.ziel)
    with tempfile.TemporaryDirectory(dir=target.parent) as folder:
        stage = Path(folder) / "maske"
        stage.mkdir()
        recipe = stage / "measurement.json"
        recipe.write_text(json.dumps(dict(objekte=a.objekt, kamera=a.kamera, ebene=a.ebene,
                                          frame=a.frame, faktor=a.faktor, szene=str(a.szene.resolve()),
                                          szene_sha256=digest(a.szene))), encoding="utf8")
        run_blender("photo_mask_blender.py", [stage], a.szene)
        data = json.loads(recipe.read_text("utf8"))
        png = stage / "mask.png"
        with Image.open(png) as im:
            hist = im.convert("L").histogram()
        data.update(maske_sha256=digest(png), vordergrund_px=sum(hist[128:]))
        recipe.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
        stage.rename(target)
    print(f"{data['vordergrund_px']} visible object pixels in {target}.")


if __name__ == "__main__":
    main()
