# Production briefs and review rounds

Intake suggests two to four local starting points based on the visual goal, input file and reference. Automatic selection looks for terms such as `interaktiv` (interactive) and `modell` (model). For an English brief, set the intended product explicitly, for example `--produkt webansicht` for an interactive view. With no inputs, intake starts with an editable film brief. `--bestand` takes an existing local file. Repeat `--referenz` for multiple references. When the journal starts, it hashes local reference files and records web addresses as source links. Image comparison needs the actual image file.

~~~text
python scripts/filmjournal.py arbeit/film.db aufnahme arbeit/aufnahme --ziel "Make a film from the existing scene" --bestand zimmer.blend
python scripts/filmjournal.py arbeit/film.db start --auftrag arbeit/aufnahme/auftrag.json
python scripts/filmjournal.py arbeit/film.db fortschritt
~~~

Before starting, edit `auftrag.json` for your subject. Use the stored `produkt` (product) values `blenderfilm` (Blender film), `webfilm` (web film), `modell` (model), `unreal`, `unity` or `webansicht` (web view). A higher `risiko` (risk) gives a shot priority for the first test and when selecting among unfinished shots. For each shot, enter the visible question (`frage`), measurement region (`region`) and relevant limits (`grenzen`). The metrics operate on pixels after EXIF orientation and compositing over neutral gray. Omit the region to test the entire image.

~~~json
{
  "produkt":"blenderfilm", "ziel":"Show the plinth edges clearly", "look":"Raking light",
  "referenzen":[], "rundenbudget":4, "qualitaet":{"engine":"CYCLES","skala":50},
  "shots":[{"id":"kante","risiko":3,"frage":"Can you see the plinth edge in the close-up?",
            "region":[10,10,80,65],"grenzen":{"kontrast":[10,110],"kantendichte":[0.02,0.9]}}]
}
~~~

In this brief, `ziel` is the goal, `referenzen` the references, `rundenbudget` the round limit and `qualitaet` the quality settings, including `skala` (resolution percentage). The rectangle starts at x0, y0 and excludes x1, y1. Each pair of limits gives a minimum and maximum. Brightness (`helligkeit`) and contrast (`kontrast`) are the mean and standard deviation of grayscale values from 0 to 255. Sharpness (`schaerfe`) is the variance of the discrete Laplacian in the image interior. Edge density (`kantendichte`) is the fraction of interior pixels with a central brightness gradient of at least 16 gray levels per pixel. Noise, material detail and resolution affect these metrics. Before setting binding thresholds, measure an accepted reference and a deliberately degraded variant at the same resolution. The journal tests measured criteria. Use the image panel or photo review to judge what a detail communicates.

~~~text
python scripts/studio.py render zimmer.blend arbeit/bilder --start 1 --end 2 --scale 50
python scripts/filmjournal.py arbeit/film.db probe kante arbeit/bilder/frame-000001.png --renderbericht arbeit/bilder/frames.json
python scripts/filmjournal.py arbeit/film.db regienotiz --shot kante "Make the joint under the seat edge more distinct."
python scripts/filmjournal.py arbeit/film.db fortschritt
~~~

The journal retains passing images with their hashes and the exact wording of direction notes. The number under `offene_regie` identifies an open note. After inspecting the image, link the evidence to the note with `probe .. --erledigt NUMBER` (mark completed). A failed test leaves the note open. Image hashes bind each image to its render report. Comparable settings include engine, pixel resolution, scale, Cycles samples, view transform, look, exposure and gamma. Old reports remain usable for their original workflows. Render a frame with the current version for new binding quality requirements.

You can check several generated variants without interacting with the desktop. Supply a JSON list such as `[{"shot":"kante","bild":"variante1.png"},{"shot":"kante","bild":"render/frame-000001.png","renderbericht":"render/frames.json","erledigt":[3]}]`. The entries specify the image (`bild`), optional render report (`renderbericht`) and completed note numbers (`erledigt`). Run `filmjournal.py arbeit/film.db probenliste varianten.json` to choose the next open shot from the candidates. Processing stops when the brief is satisfied, there are no matching candidates or the round budget runs out. `fortschritt` (progress) shows remaining rounds, next shot, valid image versions and open notes. Exit code 2 means the brief is still open or its budget is exhausted. The free-form journal remains available through `start --ziel` (start with a goal) and `runde` (round).

At handoff, `filmjournal.py .. uebergabe FILM --datenschutz-geprueft` checks the recorded evidence files, declared image goal and file properties. Confirm the privacy flag only after personally checking the content, including faces, text panels, confidential material and third-party rights. For a post, the following command produces a local MP4 checked by fully decoding it, editable post text and a checksum report.

~~~text
python scripts/filmabgabe.py arbeit/film.mp4 arbeit/sozial --format 9:16 --breite 1080 --titel "The stepped profile" --post "A closer look at the illuminated edge."
~~~

The output fits the entire frame inside the target format and adds borders as needed. It discards the original metadata and chapters. It checks the draft text for email addresses and local paths. With `--repo` it also creates a local Git working copy with the three handoff files staged. The editor decides on rights clearance and publication separately.
