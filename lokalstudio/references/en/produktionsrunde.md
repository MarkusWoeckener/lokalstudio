# Production briefs and review rounds

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Choose a workflow

Run intake from the project. With no source file, the goal selects the workflow. These examples write independent editable plans. Read `product` in each `brief.json` and the proposed tools in the adjacent `Briefing.txt`.

~~~powershell
python -B "$skill/scripts/filmjournal.py" film.db intake model-plan --goal "Create a 3D model"
python -B "$skill/scripts/filmjournal.py" film.db intake view-plan --goal "Create an interactive 3D view"
python -B "$skill/scripts/filmjournal.py" film.db intake override-plan --goal "Create a 3D model" --product web-view
~~~

The products are `model`, `web-view` and `web-view` respectively. An explicit `--product` takes precedence. For an existing project input, pass `--asset FILE`. Repeat `--reference` for additional sources. The journal hashes local references when it starts and records web addresses as source links.

## Edit the brief before the first probe

In a fresh project, prepare a film brief and a practice frame. Intake leaves the journal unstarted.

~~~powershell
python -B "$skill/scripts/filmjournal.py" film.db intake film-plan --goal "Make a film showing the jar neck"
Copy-Item -LiteralPath "$skill/references/examples/feature-measurement/front.png" -Destination frame.png -ErrorAction Stop
~~~

Edit `film-plan/brief.json` before starting the journal. This PowerShell example replaces the default shot with `neck` and sets its contrast limits. For your own film, enter the shot question, region and limits you want to test.

~~~powershell
$path = 'film-plan/brief.json'
$brief = Get-Content -LiteralPath $path -Raw -Encoding UTF8 | ConvertFrom-Json
$brief.shots = @(@{ id = 'neck'; risk = 3; question = 'Is the right neck edge distinct?'; region = @(160,35,195,65); limits = @{ contrast = @(30,60) } })
$brief | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $path -Encoding UTF8
~~~

Start the journal with the edited file. Its first probe measures the practice frame against the stored neck shot. For this image the contrast is about 41 gray levels, inside the declared range.

~~~powershell
python -B "$skill/scripts/filmjournal.py" film.db start --brief film-plan/brief.json
python -B "$skill/scripts/filmjournal.py" film.db probe neck frame.png
python -B "$skill/scripts/filmjournal.py" film.db progress
~~~

`region` contains pixel edges measured from the top left, with exclusive right and bottom edges. For a 100 × 100 image, the same 70 × 55 patch is `[10,10,80,65]` in a brief, `--region Edge:10,10,70,55` in image comparison and `[0.1,0.1,0.7,0.55]` in a panel manifest. Omit the region to use the whole image. Each limit is a minimum and maximum. Brightness and contrast are grayscale mean and standard deviation. Sharpness uses Laplacian variance. Edge density measures the fraction of interior pixels with a central gradient of at least 16 gray levels per pixel. Set thresholds using an accepted and a degraded frame at the same resolution. If several shots remain, the highest `risk` goes first. For a production render, supply its matching render report when the brief requires quality settings.

The journal retains passing images with their hashes and the exact wording of direction notes. The number under `offene_regie` identifies an open note. After inspecting the image, link the evidence to the note with `probe .. --erledigt NUMBER` (mark completed). A failed test leaves the note open. Image hashes bind each image to its render report. Comparable settings include engine, pixel resolution, scale, Cycles samples, view transform, look, exposure and gamma. Old reports remain usable for their original workflows. Render a frame with the current version for new binding quality requirements.

You can check several generated variants without interacting with the desktop. Supply a JSON list such as `[{"shot":"neck","bild":"variante1.png"},{"shot":"neck","bild":"render/frame-000001.png","renderbericht":"render/frames.json","erledigt":[3]}]`. The entries specify the image (`bild`), optional render report (`renderbericht`) and completed note numbers (`erledigt`). Run `filmjournal.py film.db probenliste varianten.json` to choose the next open shot from the candidates. Processing stops when the brief is satisfied, there are no matching candidates or the round budget runs out. `fortschritt` (progress) shows remaining rounds, next shot, valid image versions and open notes. Exit code 2 means the brief is still open or its budget is exhausted. The free-form journal remains available through `start --ziel` (start with a goal) and `runde` (round).

With a declared brief, pass the finished file to `filmjournal.py .. uebergabe FILE --datenschutz-geprueft`. A still must match a journal keeper’s SHA-256, so a byte-identical copy works. For a film exported with `studio.py cut`, keep its adjacent `film.mp4.schnitt.json`. The report ties the MP4 to the ordered source frames. Each cut segment must contain an accepted journal keeper and the film must cover every planned shot. The journal records this source check as `pruefung: belegte_quellen`. Without a brief or with `--nur-dateipruefung`, it reports the technical file check as `pruefung: dateipruefung`.

Inspect the finished content yourself, including the other frames in each segment. Use the privacy flag after checking faces, text panels, confidential material and third-party rights. For a post, the following command produces a local MP4 checked by fully decoding it, editable post text and a checksum report.

~~~powershell
python "$skill/scripts/filmabgabe.py" arbeit/film.mp4 arbeit/sozial --format 9:16 --breite 1080 --titel "The stepped profile" --post "A closer look at the illuminated edge."
~~~

The output fits the entire frame inside the target format and adds borders as needed. It discards the original metadata and chapters. It checks the draft text for email addresses and local paths. With `--repo` it also creates a local Git working copy with the three handoff files staged. The editor decides on rights clearance and publication separately.
