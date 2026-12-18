import json, sys, time
from pathlib import Path
from statistics import mean
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_device import RenderDevice

d, scale, trials, samples, check = sys.argv[-5:]
out = Path(d)
s = bpy.context.scene
s.render.resolution_percentage = int(scale)
s.render.image_settings.file_format = "PNG"
if int(samples):
    if s.render.engine != "CYCLES":
        raise ValueError("Overriding samples requires Cycles.")
    s.cycles.samples = int(samples)
starts = sorted(
    {
        s.frame_start,
        *[m.frame for m in s.timeline_markers if m.camera and s.frame_start <= m.frame <= s.frame_end],
    }
)


# The forecast covers the whole film, so decide the device for all of its frames.
device = RenderDevice(images=s.frame_end - s.frame_start + 1)
s.render.use_persistent_data = True


def render(n):
    t = time.perf_counter()
    s.frame_set(n)
    s.render.filepath = str(out / "sample.png")
    device.render(s)
    return time.perf_counter() - t


warm = render(starts[0])
groups = []
prediction = 0
low = 0
high = 0
for start, end in zip(starts, [*starts[1:], s.frame_end + 1]):
    length = end - start
    count = min(length, int(trials))
    frames = [start + min(length - 1, int((j + 0.5) * length / count)) for j in range(count)]
    durations = [render(n) for n in frames]
    expected = mean(durations) * length
    groups.append(dict(von=start, bis=end - 1, frames=frames, messungen_s=durations, prognose_s=expected))
    prediction += expected
    low += min(durations) * length
    high += max(durations) * length
report = dict(
    frames=s.frame_end - s.frame_start + 1,
    engine=s.render.engine,
    device=device.report,
    skala=int(scale),
    aufwaermen_s=warm,
    prognose_s=prediction,
    streuung_aus_stichproben_s=[low, high],
    einstellungen=groups,
)
if int(check):
    actual = [render(n) for n in range(s.frame_start, s.frame_end + 1)]
    total = sum(actual)
    report.update(
        einzelzeiten_s=actual,
        tatsaechlich_s=total,
        relativer_fehler_prozent=(prediction - total) / total * 100,
    )
(out / "forecast.json").write_text(json.dumps(report, indent=2), "utf8")
