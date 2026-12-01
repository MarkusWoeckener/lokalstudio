"""Lokale Feedfassung, Beitragsentwurf und auf Wunsch eine vorbereitete Git-Arbeitskopie."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from filmpruefung import streams
from studio import digest, ffmpeg, new_path


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("film", type=Path)
    p.add_argument("ausgabe")
    p.add_argument("--format", choices=["9:16","1:1","16:9"], required=True)
    p.add_argument("--breite", type=int, default=1080)
    p.add_argument("--titel", required=True)
    p.add_argument("--post", help="Eigener Entwurfstext. Standard verwendet Titel und Ausgabeformat.")
    p.add_argument("--repo", action="store_true", help="Ausdrücklich eine rein lokale Git-Arbeitskopie vorbereiten.")
    a=p.parse_args()
    if not (16 <= a.breite <= 4096 and a.breite % 2 == 0 and a.titel.strip()):
        p.error("Gerade Breite zwischen 16 und 4096 und einen Titel angeben.")
    body = a.post.strip() if a.post else f"Eine Filmstudie im Format {a.format}."
    text=a.titel.strip()+"\n\n"+body+"\n"
    if re.search(r"(?i)(?<![\w])(?:[a-z]:[\\/]|/users/|/home/|\\\\[^\s\\]+\\)|[\w.+-]+@[\w.-]+\.\w{2,}",text):
        p.error("Beitragsentwurf enthält einen lokalen Pfad oder eine E-Mail-Adresse. Öffentlichen Text prüfen.")
    width=a.breite
    x,y=map(int,a.format.split(":"))
    height=2*round(width*y/(2*x))
    out=new_path(a.ausgabe)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage=Path(tmp)/"abgabe"
        stage.mkdir()
        source=a.film.resolve(strict=True)
        video=stage/"Film.mp4"
        # Keep the entire source frame; fit letterboxing in display coordinates including anamorphic media.
        vf=(f"scale=w='if(gt(dar,{width}/{height}),{width},max(2,trunc({height}*dar/2)*2))':"
            f"h='if(gt(dar,{width}/{height}),max(2,trunc({width}/dar/2)*2),{height})',"
            f"setsar=1,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:black")
        subprocess.run([ffmpeg(),"-nostdin","-hide_banner","-loglevel","error","-i",str(source),"-map","0:v:0",
                        "-map","0:a:0?","-map_metadata","-1","-map_chapters","-1","-vf",vf,
                        "-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart",str(video)],check=True)
        info=streams(video)
        if info["bildgroesse"] != [width,height]:
            raise ValueError("Die dekodierten Abmessungen entsprechen nicht dem Auftrag.")
        (stage/"Beitrag.txt").write_text(text,"utf8")
        report=dict(format=a.format,quelle_sha256=digest(source),film_sha256=digest(video),
                    beitrag_sha256=digest(stage/"Beitrag.txt"),dekodiert=info,
                    metadaten="Quelldatei-Metadaten und Kapitel beim Export verworfen",
                    inhaltssichtung="offen",lokale_git_arbeitskopie=a.repo)
        (stage/"Abgabe.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
        if a.repo:
            subprocess.run(["git","init","-q",str(stage)],check=True)
            subprocess.run(["git","-C",str(stage),"add","--","Film.mp4","Beitrag.txt","Abgabe.json"],check=True)
        stage.rename(out)
    print(out)


if __name__ == "__main__":
    main()
