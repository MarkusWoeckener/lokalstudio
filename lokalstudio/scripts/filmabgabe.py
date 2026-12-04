"""Prepare a local feed video, a draft post and an optional Git working copy."""

from cli_help import ArgumentParser
import json
import re
import subprocess
import tempfile
from pathlib import Path

from filmpruefung import streams
from studio import digest, ffmpeg, new_path


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("film", type=Path)
    p.add_argument("ausgabe", metavar="output")
    p.add_argument("--format", choices=["9:16","1:1","16:9"], required=True)
    p.add_argument("--width", "--breite", dest="breite", type=int, default=1080)
    p.add_argument("--title", "--titel", dest="titel", required=True)
    p.add_argument("--post", help="Custom draft text. Defaults to the title and output format.")
    p.add_argument("--repo", action="store_true", help="Prepare a local Git working copy.")
    a=p.parse_args()
    if not (16 <= a.breite <= 4096 and a.breite % 2 == 0 and a.titel.strip()):
        p.error("Specify an even width between 16 and 4096 and a title.")
    body = a.post.strip() if a.post else f"A film study in {a.format} format."
    text=a.titel.strip()+"\n\n"+body+"\n"
    if re.search(r"(?i)(?<![\w])(?:[a-z]:[\\/]|/users/|/home/|\\\\[^\s\\]+\\)|[\w.+-]+@[\w.-]+\.\w{2,}",text):
        p.error("The draft contains a local path or email address. Review the text before publishing.")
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
            raise ValueError("Decoded dimensions differ from the requested dimensions.")
        (stage/"Beitrag.txt").write_text(text,"utf8")
        report=dict(format=a.format,quelle_sha256=digest(source),film_sha256=digest(video),
                    beitrag_sha256=digest(stage/"Beitrag.txt"),dekodiert=info,
                    metadaten="Source metadata and chapters were removed during export",
                    inhaltssichtung="offen",lokale_git_arbeitskopie=a.repo)
        (stage/"Abgabe.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),"utf8")
        if a.repo:
            subprocess.run(["git","init","-q",str(stage)],check=True)
            subprocess.run(["git","-C",str(stage),"add","--","Film.mp4","Beitrag.txt","Abgabe.json"],check=True)
        stage.rename(out)
    print(out)


if __name__ == "__main__":
    main()
