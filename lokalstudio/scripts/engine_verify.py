"""Check the built-in gold-ball encounter across both engines and both encoded soundtracks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image


def check(project,ffmpeg):
    score=json.loads((project/"score.json").read_text())
    pictures=sorted((project/"frames").glob("clip_*.png"))
    expected=[f"clip_{frame:04}.png" for frame in range(score["length"])]
    if [path.name for path in pictures]!=expected:
        raise ValueError("Unvollständige Bildfolge")
    frames=np.stack([np.asarray(Image.open(p).convert("RGB")) for p in pictures])
    if frames.shape!=(48,360,640,3):
        raise ValueError("Der Vergleich erwartet die mitgelieferte 48-Bilder-Testszene")
    def changed(a,b):
        return int(np.any(np.abs(frames[a].astype(int)-frames[b])>8,axis=2).sum())
    def center(frame):
        red,green,blue=frames[frame].astype(int).transpose(2,0,1)
        gold=(red>110)&(green>blue*1.45+15)&(red>blue*1.65+15)&(green>.52*red)
        # The sphere is among the hands, below the faces and over the ground.
        gold[:110]=False
        gold[215:]=False
        gold[:,:240]=False
        gold[:,370:]=False
        y,x=np.where(gold)
        if len(x)<100:
            raise ValueError(f"Kein klarer Goldbereich in Bild {frame}")
        return round(float(np.median(x)),1)
    def left_head(frame):
        # Silhouette against the dark background, clear of the animated hand.
        y,x=np.where(frames[frame,75:135,160:245].max(axis=2)>100)
        return round(float(np.median(x)+160),1)
    ff=[str(ffmpeg),"-hide_banner","-loglevel","error","-i",str(project/"Encounter.mp4")]
    decoded=subprocess.run(ff+["-map","0:v:0","-pix_fmt","gray","-f","rawvideo","-"],
                           capture_output=True,check=True).stdout
    audio=subprocess.run(ff+["-map","0:a:0","-ar","48000","-ac","1","-f","s16le","-"],
                         capture_output=True,check=True).stdout
    samples=np.frombuffer(audio,dtype="<i2")
    onset=float(np.flatnonzero(np.abs(samples.astype(int))>3000)[0]/48000)
    result=dict(images=len(pictures),width=640,height=360,fps=score["fps"],
                decoded_frames=len(decoded)//(640*360),audio_onset_s=round(onset,5),
                audio_peak=int(np.abs(samples.astype(int)).max()),
                approach_pixels=changed(5,13),pause_pixels=[changed(13,f) for f in range(14,19)],
                release_pixels=changed(18,26),cut_pixels=changed(27,28),
                head_x_reaction=[left_head(f) for f in (18,19,20,23)],
                ball_x_frame18=center(18),ball_x_frame26=center(26))
    if (result["decoded_frames"]!=48 or result["approach_pixels"]<20 or
        max(result["pause_pixels"])>25 or result["release_pixels"]<100 or
        result["cut_pixels"]<5000 or result["ball_x_frame26"]-result["ball_x_frame18"]<12 or
        abs(result["head_x_reaction"][1]-result["head_x_reaction"][0])<3 or
        abs(result["head_x_reaction"][3]-result["head_x_reaction"][0])>1 or
        abs(onset-score["cue"]/score["fps"])>.01):
        raise ValueError(f"Bewegungs- oder Audioprüfung fehlgeschlagen: {result}")
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unity",type=Path,required=True)
    parser.add_argument("--unreal",type=Path,required=True)
    parser.add_argument("--ffmpeg",type=Path,required=True)
    args=parser.parse_args()
    result={name:check(getattr(args,name),args.ffmpeg) for name in ("unity","unreal")}
    for file in ("score.json","StudioProp.fbx"):
        left=args.unity/file
        right=args.unreal/file
        if file=="StudioProp.fbx" and not left.exists() and not right.exists():
            continue
        if left.read_bytes()!=right.read_bytes():
            raise ValueError(f"Unterschiedliche Szeneneingabe: {file}")
        result[file+"_sha256"]=hashlib.sha256(left.read_bytes()).hexdigest()
    if (args.unity/"StudioProp.fbx").exists():
        if "Imported prop vertices " not in (args.unity/"player.log").read_text(errors="replace"):
            raise ValueError("Unity-Player hat die importierte Requisite nicht bestätigt")
        if "Imported studio prop /Game/" not in (args.unreal/"build.log").read_text(errors="replace"):
            raise ValueError("Unreal hat die importierte Requisite nicht bestätigt")
    print(json.dumps(result,indent=2))
