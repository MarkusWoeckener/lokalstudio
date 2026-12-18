"""Pick the Cycles device inside Blender: a tested graphics card where it saves time, else the processor.

LOKALSTUDIO_DEVICE accepts auto (default), cpu and gpu. Run as a script, this file tests one card type.
"""
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))  # Blender does not add it for --python.
from blender_launch import threads

TYPES = ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL")
CACHE = Path.home() / ".cache" / "lokalstudio" / "render-device.json"
SMALL = 1_000_000  # Pixel samples that finish on the processor before a card has loaded its kernels.
TEST_TIMEOUT_S = 600  # The first use of a card may compile kernels for minutes.
RETRY_FAILED_S = 24 * 3600
MARK = "LOKALSTUDIO-CARD-TEST "


def preferences():
    import bpy

    return bpy.context.preferences.addons["cycles"].preferences


def supported_cards():
    """Cards that this Blender build can use. Blender leaves out cards that are too old."""
    prefs = preferences()
    built = {entry[0] for entry in prefs.get_device_types(None)}
    return [(kind, card.name, card.id) for kind in TYPES if kind in built
            for card in prefs.get_devices_for_type(kind) if card.type == kind]


def enable(kind, ids):
    prefs = preferences()
    prefs.compute_device_type = kind
    prefs.get_devices()
    for card in prefs.devices:
        card.use = card.type == kind and card.id in ids


def denoise_on_card(scene, card):
    """Denoising on the processor can take several times longer than the render itself."""
    if hasattr(scene.cycles, "denoising_use_gpu"):
        scene.cycles.denoising_use_gpu = card


def driver_versions():
    """Versions that change with a driver update, read without vendor tools."""
    found = [platform.platform()]
    if sys.platform == "win32":
        import winreg

        path = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as adapters:
            for index in range(winreg.QueryInfoKey(adapters)[0]):
                try:
                    with winreg.OpenKey(adapters, winreg.EnumKey(adapters, index)) as adapter:
                        found.append(winreg.QueryValueEx(adapter, "DriverVersion")[0])
                except OSError:
                    continue  # The Properties subkey is not an adapter.
    else:
        for name in ("/sys/module/nvidia/version", "/sys/module/amdgpu/version", "/opt/rocm/.info/version"):
            try:
                found.append(Path(name).read_text().strip())
            except OSError:
                continue
    return found


def first_line(error):
    return str(error).strip().partition("\n")[0].removeprefix("Error: ")


def test_scene():
    import bpy

    bpy.ops.wm.read_factory_settings()
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, -1))
    scene.render.engine = "CYCLES"
    scene.render.resolution_x = scene.render.resolution_y = 320
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.cycles.samples = 64
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = True
    scene.render.use_persistent_data = True
    return scene


def test_cards(kind, folder):
    """Render the same small image on the processor and on each card of one type."""
    import bpy
    import numpy as np

    cards = [card for card in supported_cards() if card[0] == kind]
    scene = test_scene()

    def picture(name):
        scene.render.filepath = str(Path(folder) / name)
        bpy.ops.render.render(write_still=True)  # Loads kernels.
        start = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        seconds = time.perf_counter() - start
        image = bpy.data.images.load(scene.render.filepath)
        pixels = np.empty(len(image.pixels), dtype=np.float32)
        image.pixels.foreach_get(pixels)
        return pixels, seconds

    scene.cycles.device = "CPU"
    expected, cpu_seconds = picture("cpu.png")
    results = []
    for index, (_, name, identity) in enumerate(cards):
        enable(kind, {identity})
        scene.cycles.device = "GPU"
        denoise_on_card(scene, True)
        try:
            pixels, seconds = picture(f"card-{index}.png")
        except RuntimeError as error:
            results.append(dict(name=name, id=identity, error=first_line(error)))
            continue
        difference = float(np.abs(pixels - expected).mean())
        results.append(dict(name=name, id=identity, seconds=seconds, difference=difference,
                            **({} if difference < 0.02 else {"error": "The test image is wrong."})))
    print(MARK + json.dumps(dict(cpu_seconds=cpu_seconds, cards=results)), flush=True)


def test_type(kind):
    """Run the test in its own process so that a driver crash cannot end the actual job."""
    import bpy

    with tempfile.TemporaryDirectory(prefix="lokalstudio-card-") as folder:
        command = [bpy.app.binary_path, "--background", "--factory-startup", "--disable-autoexec",
                   "--threads", str(threads()), "--python-exit-code", "1", "--python", str(Path(__file__).resolve()), "--", kind, folder]
        try:
            done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                  timeout=TEST_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return dict(cards=[], error=f"The test image took longer than {TEST_TIMEOUT_S} s.")
    for line in done.stdout.splitlines():
        if line.startswith(MARK):
            return json.loads(line[len(MARK):])
    cause = next((line for line in reversed(done.stdout.splitlines()) if "Error" in line), "")
    return dict(cards=[], error=f"The test render ended with code {done.returncode}. {cause}".strip())


def examine(cards):
    problems = []
    for kind in dict.fromkeys(card[0] for card in cards):
        result = test_type(kind)
        working = [card for card in result["cards"] if "error" not in card]
        if not working:
            errors = [f"{card['name']}: {card['error']}" for card in result["cards"]] or [result.get("error", "")]
            problems.append(f"{kind} {'; '.join(errors)}")
            continue
        best = min(working, key=lambda card: card["seconds"])
        # Identical cards can share an image. A slower second card would hold the faster one back.
        ids = [card["id"] for card in working if card["name"] == best["name"]]
        return dict(kind=kind, name=best["name"], ids=ids, card_seconds=best["seconds"],
                    cpu_seconds=result["cpu_seconds"])
    return dict(problem="The card test failed. " + " ".join(problems), time=time.time())


def tested_card(retry=False):
    """Return the stored test result, or test once per card, driver and Blender version."""
    import bpy

    cards = supported_cards()
    if not cards:
        return dict(problem="Blender found no supported graphics card.")
    build = bpy.app.build_hash.decode("ascii", "replace")
    state = json.dumps([bpy.app.version_string, build, cards, driver_versions()])
    key = hashlib.sha256(state.encode()).hexdigest()
    try:
        stored = json.loads(CACHE.read_text(encoding="utf-8"))
        if not isinstance(stored, dict):
            stored = {}
    except (OSError, ValueError):
        stored = {}
    result = stored.get(key)
    if result and not ("problem" in result and (retry or time.time() - result["time"] > RETRY_FAILED_S)):
        return result
    print("Testing the graphics card once for this Blender and driver version.", flush=True)
    result = examine(cards)
    stored.pop(key, None)
    stored = dict([*stored.items(), (key, result)][-8:])
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        staged = CACHE.with_name(f"{CACHE.name}.{os.getpid()}.tmp")
        staged.write_text(json.dumps(stored, indent=2), encoding="utf-8")
        os.replace(staged, CACHE)
    except OSError as error:
        print(f"Cannot store the card test: {error}", flush=True)
    return result


class RenderDevice:
    """Decide once, at the first Cycles image, and keep the device for comparable images."""

    def __init__(self, images=1):
        self.images = images
        self.report = None

    def use(self, scene, device, reason, kind=None):
        self.apply(scene, kind is not None)
        report = dict(device=device, type=kind or "CPU", reason=reason)
        if report != self.report:
            print(f"Render device: {device} ({kind or 'CPU'}). {reason}", flush=True)
        self.report = report

    @staticmethod
    def apply(scene, card):
        scene.cycles.device = "GPU" if card else "CPU"
        denoise_on_card(scene, card)

    def processor(self, scene, reason):
        self.use(scene, "processor", reason)

    def choose(self, scene, pixel_samples):
        choice = (os.environ.get("LOKALSTUDIO_DEVICE") or "auto").lower()
        if choice not in ("auto", "cpu", "gpu"):
            raise ValueError("Set LOKALSTUDIO_DEVICE to auto, cpu or gpu.")
        if choice == "cpu":
            return self.processor(scene, os.environ.get("LOKALSTUDIO_DEVICE_REASON") or "Requested.")
        if choice == "auto" and pixel_samples * self.images < SMALL:
            return self.processor(scene, "A small job finishes sooner without loading the graphics card.")
        card = tested_card(retry=choice == "gpu")
        if "problem" in card:
            return self.processor(scene, card["problem"])
        if choice == "auto" and card["card_seconds"] >= card["cpu_seconds"]:
            return self.processor(scene, f"{card['name']} was slower than the processor in the test.")
        enable(card["kind"], set(card["ids"]))
        self.use(scene, card["name"], "Requested." if choice == "gpu" else "Passed the test render.", card["kind"])

    def run(self, scene, operation, pixel_samples):
        """Run one Cycles operation and repeat it on the processor if the card fails."""
        if self.report is None:
            self.choose(scene, pixel_samples)
        self.apply(scene, self.report["type"] != "CPU")
        if self.report["type"] == "CPU":
            return operation()
        try:
            return operation()
        except RuntimeError as error:
            self.processor(scene, f"The graphics card failed: {first_line(error)}")
            return operation()

    def render(self, scene, **options):
        import bpy

        def operation():
            return bpy.ops.render.render(write_still=True, scene=scene.name, **options)

        if scene.render.engine != "CYCLES":
            return operation()
        size = scene.render.resolution_percentage / 100
        pixels = scene.render.resolution_x * scene.render.resolution_y * size * size
        return self.run(scene, operation, pixels * scene.cycles.samples)


if __name__ == "__main__":
    test_cards(*sys.argv[sys.argv.index("--") + 1:])
