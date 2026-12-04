"""Create, render or update a local Blender film from an art-direction preset and shot list."""
from cli_help import ArgumentParser
import argparse

from plan_fields import plan_fields
import json
import tempfile
from pathlib import Path
from studio import run_blender, new_path

LOOKS = ["zimmer", "wald", "wiese", "meer", "nacht", "orbital", "material", "makro", "optikvergleich"]


def prepare_film(a, stage):
    from produktion import cut_plan, save_json

    path = a.shots.resolve(strict=True)
    film = plan_fields(json.loads(path.read_text(encoding="utf-8-sig")), 'film')
    cut_plan(argparse.Namespace(plan=path), stage)
    cut_file = stage / "schnitt.json"
    cut = json.loads(cut_file.read_text(encoding="utf-8"))
    jobs = []
    for index, (shot, clip) in enumerate(zip(film["einstellungen"], cut["shots"]), 1):
        name = f"einstellung-{index:03d}"
        run_blender("drehplan_blender.py", [path, index - 1, stage / name,
                    a.engine or "beibehalten", int(a.vorschau)], a.szene)
        clip["frames"] = f"bilder-{index:03d}"
        clip.pop("pattern", None)
        jobs.append(dict(id=shot["id"], motiv=shot["motiv"], kamera=shot["kamera"],
                         szene=name + ".blend", bilder=clip["frames"], von=shot["start"], bis=shot["end"]))
    save_json(cut_file, cut)
    save_json(stage / "drehplan.json", dict(titel=film["titel"], fps=film["fps"], einstellungen=jobs))


def main():
    p = ArgumentParser(description=__doc__)
    aliases = {'shot-list': 'shotliste', 'shooting-plan': 'drehplan', 'room': 'zimmer', 'forest': 'wald', 'meadow': 'wiese', 'sea': 'meer', 'night': 'nacht', 'macro': 'makro', 'optics-comparison': 'optikvergleich'}
    p.add_argument("look", choices=LOOKS + ["shotliste", "drehplan"] + list(aliases))
    p.add_argument("ausgabe", metavar="output")
    p.add_argument("--scene", "--szene", dest="szene", type=Path)
    p.add_argument("--shots", type=Path)
    p.add_argument("--engine", choices=["CYCLES", "BLENDER_EEVEE"])
    p.add_argument("--frame", "--bild", dest="bild", type=int)
    p.add_argument("--world", "--welt", dest="welt", type=Path, help="JSON with wave dimensions or station radius in metres.")
    p.add_argument("--preview", "--vorschau", dest="vorschau", action="store_true", help="Render one preview frame per shot in the shooting plan.")
    a = p.parse_args()
    a.look = aliases.get(a.look, a.look)
    if a.look in ("shotliste", "drehplan") and (not a.szene or not a.shots):
        p.error("Shot lists and shooting plans require --szene and --shots.")
    if a.vorschau and a.look != "drehplan":
        p.error("Use --vorschau with drehplan.")
    target = new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "studio"
        stage.mkdir()
        if a.look == "drehplan":
            prepare_film(a, stage)
            stage.rename(target)
            return
        still = a.bild if a.bild is not None else ("auto" if a.look == "shotliste" else 1)
        flags = [a.look, stage, a.engine or ("beibehalten" if a.look == "shotliste" else "CYCLES"), still]
        if a.shots:
            flags.append(a.shots.resolve(strict=True))
        if a.welt:
            flags.extend(["--welt", a.welt.resolve(strict=True)])
        run_blender("atelier_szene.py", flags, a.szene)
        stage.rename(target)


if __name__ == "__main__":
    main()
