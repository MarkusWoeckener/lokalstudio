"""Exercise device choice, the stored card test and the processor fallback in background Blender.

Run: blender -b --factory-startup --python-exit-code 1 -P tests/blender_render_device.py -- lokalstudio
A machine without a supported card checks the choice and the fallback with a simulated card.
"""
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest import mock

import bpy

sys.path.insert(0, str(Path(sys.argv[sys.argv.index("--") + 1]).resolve() / "scripts"))
import render_device
from render_device import RenderDevice

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.render.resolution_x = scene.render.resolution_y = 64
scene.render.resolution_percentage = 100
scene.cycles.samples = 2
card = dict(kind="OPTIX", name="Test card", ids=["x"], card_seconds=0.1, cpu_seconds=1.0)


def choose(samples, choice="auto", **result):
    device = RenderDevice()
    with mock.patch.dict(os.environ, LOKALSTUDIO_DEVICE=choice), \
         mock.patch.object(render_device, "tested_card", return_value=result or card) as test, \
         mock.patch.object(render_device, "enable"):
        device.choose(scene, samples)
    return device.report, test.called


large = render_device.SMALL
assert choose(large - 1) == (dict(device="processor", type="CPU",
    reason="A small job finishes sooner without loading the graphics card."), False)
report, tested = choose(large)
assert (report["device"], report["type"], tested) == ("Test card", "OPTIX", True), report
assert scene.cycles.device == "GPU"
assert choose(1, "gpu")[0]["type"] == "OPTIX"
assert choose(large, "cpu") == (dict(device="processor", type="CPU", reason="Requested."), False)
assert "slower" in choose(large, **{**card, "card_seconds": 2.0})[0]["reason"]
assert choose(large, problem="No card.")[0]["reason"] == "No card."
try:
    choose(large, "cuda")
except ValueError as error:
    assert "LOKALSTUDIO_DEVICE" in str(error)
else:
    raise AssertionError("An unknown device was accepted.")

# A card that fails during the job: the same operation finishes on the processor.
device = RenderDevice()
device.report = dict(device="Test card", type="OPTIX", reason="Passed the test render.")
used = []


def operation():
    used.append(scene.cycles.device)
    if scene.cycles.device == "GPU":
        raise RuntimeError("Error: System is out of GPU memory\nError: second line")
    return {"FINISHED"}


assert device.run(scene, operation, large) == {"FINISHED"} and used == ["GPU", "CPU"]
assert device.report["reason"] == "The graphics card failed: System is out of GPU memory", device.report
device.run(scene, operation, large)
assert used == ["GPU", "CPU", "CPU"]  # The failed card is not tried again in this job.

with TemporaryDirectory() as folder:
    cache = Path(folder) / "nested" / "device.json"
    cards = [("OPTIX", "Test card", "x")]
    driver = ["1"]
    with mock.patch.object(render_device, "CACHE", cache), \
         mock.patch.object(render_device, "supported_cards", lambda: cards), \
         mock.patch.object(render_device, "driver_versions", lambda: driver), \
         mock.patch.object(render_device, "examine", return_value=card) as examine:
        assert render_device.tested_card() == render_device.tested_card() == card
        assert examine.call_count == 1
        driver = ["2"]
        render_device.tested_card()
        assert examine.call_count == 2, "A driver update must repeat the test."
        cards = []
        assert "no supported" in render_device.tested_card()["problem"]
        cards, driver = [("HIP", "Other card", "y")], ["2"]
        examine.return_value = dict(problem="Broken.", time=0)
        render_device.tested_card()
        render_device.tested_card()
        assert examine.call_count == 4, "An old failure must be tested again."
        cache.write_text("damaged")
        render_device.tested_card()
        assert len(json.loads(cache.read_text())) == 1

    # The real cards of this machine, through the same path as a normal job.
    # LOKALSTUDIO_DEVICE=cpu leaves the cards out where a virtual one only runs into the time limit.
    real = "cpu" if os.environ.get("LOKALSTUDIO_DEVICE") == "cpu" else "gpu"
    with mock.patch.object(render_device, "CACHE", cache), mock.patch.dict(os.environ, LOKALSTUDIO_DEVICE=real):
        scene.render.filepath = str(Path(folder) / "image.png")
        device = RenderDevice()
        device.render(scene)
        assert Path(scene.render.filepath).is_file()
        print("Real device:", device.report)
        # A card may fail, but the test script itself must run.
        assert "ended with code 1" not in device.report["reason"], device.report
