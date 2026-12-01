"""Fit a perspective Blender camera to marked 3D / photo correspondences."""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from studio import digest, new_path, run_blender


def planar_pose(world, rays):
    """Known-intrinsics homography for a plane in arbitrary world orientation."""
    _, _, axes = np.linalg.svd(world, full_matrices=False)
    basis = np.column_stack((axes[0], axes[1], np.cross(axes[0], axes[1])))
    plane = np.column_stack(((world @ basis)[:, :2], np.ones(len(world))))
    equations = np.zeros((2 * len(world), 9))
    equations[::2, :3] = plane
    equations[1::2, 3:6] = plane
    equations[::2, 6:] = -rays[:, :1] * plane
    equations[1::2, 6:] = -rays[:, 1:] * plane
    if np.linalg.matrix_rank(equations) < 8:
        raise ValueError("Die Passpunkte bestimmen keine ebene Perspektivabbildung.")
    h = np.linalg.svd(equations)[2][-1].reshape(3, 3)
    h *= np.sign(h[2, 2]) * 2 / (np.linalg.norm(h[:, 0]) + np.linalg.norm(h[:, 1]))
    pose = np.column_stack((h[:, 0], h[:, 1], np.cross(h[:, 0], h[:, 1]))) @ basis.T
    u, _, vt = np.linalg.svd(pose)
    return Rotation.from_matrix(u @ vt), h[:, 2]


def solve(xyz, pixels, size, fixed_focal=None):
    center = (np.asarray(size) - 1) / 2
    origin = xyz.mean(axis=0)
    model_scale = np.linalg.norm(xyz - origin, axis=1).max()
    rank = np.linalg.matrix_rank(xyz - origin)
    if rank < 2:
        raise ValueError("Die Weltpunkte liegen auf einer Geraden.")
    if rank == 2 and fixed_focal is None:
        raise ValueError("Für ebene Passpunkte die kalibrierte Brennweite in Pixeln angeben.")
    world = (xyz - origin) / model_scale
    if np.linalg.matrix_rank(pixels-pixels.mean(axis=0)) < 2:
        raise ValueError("Bildpunkte liegen auf einer Geraden.")
    # Initialize rotation by weak perspective. Fit a proper right-handed basis.
    axes = np.linalg.lstsq(world, pixels - pixels.mean(axis=0), rcond=None)[0].T
    if np.linalg.matrix_rank(axes)<2:
        raise ValueError("Die Punkte bestimmen keine Blickrichtung.")
    a,b = axes / np.linalg.norm(axes,axis=1)[:,None]
    u,_,vt = np.linalg.svd([a,b,np.cross(a,b)])
    rot = Rotation.from_matrix(u@vt)
    if rank == 2:
        rot, plane_trans = planar_pose(world, (pixels-center)/fixed_focal)
    turned = rot.apply(world)
    lower, upper = .10*max(size), 16*max(size)
    def unpack(params):
        focal = fixed_focal if fixed_focal is not None else np.exp(params[6])
        return Rotation.from_rotvec(params[:3]), params[3:6], focal
    def errors(params):
        rotation, trans, focal = unpack(params)
        coords = rotation.apply(world) + trans
        xy = focal * coords[:,:2] / np.maximum(coords[:,2:], 1e-5) + center
        return (xy-pixels).ravel()
    solutions = []
    for start in ([fixed_focal] if fixed_focal is not None else [max(size)*v for v in (.55,1.5,4)]):
        rays = (pixels-center)/start
        blocks = np.tile(np.eye(2,3),(len(xyz),1))
        blocks[:,2] = -rays.ravel()
        trans = np.linalg.lstsq(blocks,(rays*turned[:,2:]-turned[:,:2]).ravel(),rcond=None)[0]
        if rank == 2:
            trans = plane_trans
        params = np.r_[rot.as_rotvec(),trans]
        lo, hi = np.full(6,-np.inf), np.full(6,np.inf)
        if fixed_focal is None:
            params,lo,hi = np.r_[params,np.log(start)],np.r_[lo,np.log(lower)],np.r_[hi,np.log(upper)]
        fit = least_squares(errors, params, bounds=(lo,hi), max_nfev=1500)
        R,t,f = unpack(fit.x)
        if fit.success and np.all((R.apply(world)+t)[:,2]>0):
            solutions.append((fit.cost,R,t,f))
    if not solutions:
        raise ValueError("Keine Kameralösung vor dem Motiv. Punktzuordnung prüfen.")
    _,R,t,f = min(solutions,key=lambda item:item[0])
    return R.as_matrix(), model_scale*t-R.apply(origin), float(f), (
        fixed_focal is None and (f<lower*1.001 or f>upper*.999))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("blend",type=Path); p.add_argument("foto",type=Path); p.add_argument("punkte",type=Path)
    p.add_argument("--ausgabe",required=True); p.add_argument("--brennweite-px",type=float)
    p.add_argument("--max-kontrollfehler-px", type=float, help="Zulässiger größter Fehler an einer zurückgehaltenen Kontrollmarke")
    args=p.parse_args()
    if args.max_kontrollfehler_px is not None and not (np.isfinite(args.max_kontrollfehler_px) and args.max_kontrollfehler_px >= 0):
        p.error("Kontrollgrenze muss endlich und nichtnegativ sein.")
    if args.brennweite_px is not None and not (np.isfinite(args.brennweite_px) and args.brennweite_px>0):
        p.error("Die Brennweite muss positiv und endlich sein.")
    with Image.open(args.foto) as im:
        size = ImageOps.exif_transpose(im).size
    data=json.loads(args.punkte.read_text(encoding="utf-8-sig"))
    rows=data['points']
    world=np.array([v['xyz'] for v in rows],dtype=float)
    pixels=np.array([v['px'] for v in rows],dtype=float)
    if (world.shape!=(len(rows),3) or pixels.shape!=(len(rows),2) or
            not np.isfinite(world).all() or not np.isfinite(pixels).all() or
            np.any(pixels<0) or np.any(pixels>=size)):
        p.error("Drei endliche Weltkoordinaten und zwei Pixelkoordinaten innerhalb des Fotos je Punkt angeben.")
    if any(v['role'] not in ('fit','check') or not v['name'] for v in rows) or len({v['name'] for v in rows}) != len(rows):
        p.error("Name und Rolle fit/check je Punkt angeben.")
    use=np.array([v['role']=='fit' for v in rows],dtype=bool)
    if not use.any() or not (~use).any():
        p.error("Passpunkte und eine separate Kontrollmarke angeben.")
    planar = np.linalg.matrix_rank(world[use] - world[use].mean(axis=0)) == 2
    minimum = 4 if planar and args.brennweite_px is not None else 6
    if len(np.unique(world[use],axis=0))<minimum or len(np.unique(pixels[use],axis=0))<minimum:
        p.error(f"Mindestens {minimum} verschiedene Passpunkte erforderlich. Vier ebene Punkte benötigen --brennweite-px.")
    if set(map(tuple,world[use])) & set(map(tuple,world[~use])) or set(map(tuple,pixels[use])) & set(map(tuple,pixels[~use])):
        p.error("Pass- und Kontrollpunkte müssen getrennt sein.")
    R,t,f,limit=solve(world[use],pixels[use],size,args.brennweite_px)
    camera=world@R.T+t
    if (camera[:,2]<=0).any():
        p.error("Mindestens ein Punkt liegt hinter der Kamera.")
    projected=f*camera[:,:2]/camera[:,2:]+(np.asarray(size)-1)/2
    error=np.linalg.norm(projected-pixels,axis=1)
    for row,xy,e in zip(rows,projected,error):
        row.update(projiziert_px=xy.tolist(),fehler_px=float(e))
    matrix=np.eye(4)
    matrix[:3,:3]=R.T@np.diag([1,-1,-1])
    matrix[:3,3]=-R.T@t
    report=dict(bildgroesse=size,quelle_foto=args.foto.name,brennweite_px=f,
                passpunktlage="planar" if planar else "raeumlich",
                brennweite_fix=args.brennweite_px is not None,brennweite_an_suchgrenze=bool(limit),
                matrix_world=matrix.tolist(),points=rows)
    for key,subset in [('fit',use),('check',~use)]:
        e=error[subset]
        report[key]=dict(n=len(e),rmse_px=float(np.sqrt(np.mean(e**2))),median_px=float(np.median(e)),max_px=float(e.max()))
    for name, path in (("foto",args.foto),("passpunkte",args.punkte),("szene",args.blend)):
        report[name+"_sha256"]=digest(path)
    bound=args.max_kontrollfehler_px
    report["abnahme"]=dict(max_kontrollfehler_px=bound,bestanden=None if bound is None else report["check"]["max_px"]<=bound)
    dest=new_path(args.ausgabe)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        staged=Path(tmp)/'ergebnis'; staged.mkdir()
        (staged/'kamera.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        shutil.copyfile(args.punkte,staged/'passpunkte.json')
        run_blender('fotokamera_blender.py',[staged],args.blend)
        staged.rename(dest)
    print(f"Kontrollpunkte: {report['check']['n']}, RMS {report['check']['rmse_px']:.2f} Pixel.")
    if report["abnahme"]["bestanden"] is False:
        print(f"Kontrollgrenze überschritten: {report['check']['max_px']:.2f} > {bound:.2f} Pixel.",file=sys.stderr)
        return 2
    return 0


if __name__=='__main__':
    raise SystemExit(main())
