"""Run the installed reflection review and measure the stripe on the backrest."""
import hashlib
from pathlib import Path
from statistics import median
import subprocess
import sys

from PIL import Image, ImageChops


def stripe(image, row):
    scan = image.crop((0, row, image.width, row + 1)).convert("L")
    return median(x for x in range(image.width) if scan.getpixel((x, 0)) > 145)


def check_sweep(skill, project, blender):
    source = skill / "references/examples/assembly-lattice/original.blend"
    subprocess.run([blender, "-b", "--factory-startup", "--disable-autoexec", source, "--python-exit-code",
                    "1", "-P", Path(__file__).with_name("blender_dented_backrest.py"), "--", project], check=True)
    inputs = [project / name for name in ("dented.blend", "corrected.blend")]
    hashes = [hashlib.sha256(path.read_bytes()).digest() for path in inputs]
    subprocess.run([sys.executable, skill / "scripts/studio.py", "reflection-sweep", *(p.name for p in inputs),
                    "Backrest", "sweep", "--target", "0", "0.047", "0.075", "--view", "0", "1", "0",
                    "--width", "0.62"], cwd=project, check=True)
    assert hashes == [hashlib.sha256(path.read_bytes()).digest() for path in inputs]
    previous = 0
    for step in range(1, 6):
        filename = f"{step:02d}.png"
        with Image.open(project / "sweep/before" / filename) as before, \
             Image.open(project / "sweep/after" / filename) as after:
            assert before.size == after.size == (768, 384)
            assert not ImageChops.difference(before.getchannel("A"), after.getchannel("A")).getbbox()
            smooth = stripe(after, 125)
            assert smooth > previous + 75
            assert abs(stripe(before, 125) - smooth) <= 3
            assert abs(stripe(after, 192) - smooth) <= 3
            previous = smooth
            if step == 3:
                kink = stripe(before, 192) - stripe(before, 125)
                assert kink > 25, kink
                print(f"Frame 03: dent {kink:+g} px, corrected {stripe(after, 192) - smooth:+g} px.")


if __name__ == "__main__":
    skill, project = (Path(arg).resolve() for arg in sys.argv[1:])
    sys.path.insert(0, str(skill / "scripts"))
    from studio import blender
    check_sweep(skill, project, blender())
