# Film critique, CGI indicators and revision rounds

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Review cuts and movement

In the normal blind-review manifest, set `filmframes` to two to eight increasing, zero-based frame indices. The reference and every candidate must include these frames. The local image reviewer sees a sheet arranged in reading order with the actual presentation times for each version. It can describe changes in the chosen crop and the visible sequence. Watch the film at playback speed to judge the fluidity of motion.

~~~json
{"reference":"vorlage.mp4","candidates":{"Draft":"film.mp4"},"filmframes":[0,2,5,7],
 "criteria":["The scene begins with a visible image and ends in black."],
 "panelregeln":{"The scene begins with a visible image and ends in black.":{"minimum":3,"schweregrad":"kritisch",
    "filmgrenzen":[{"frame":0,"merkmal":"grauwert","bereich":[15,220]},
                   {"frame":7,"merkmal":"grauwert","bereich":[0,2]}]}}}
~~~

~~~powershell
python "$skill/scripts/bildregie.py" panel filmplan.json arbeit/filmkritik --verbindlich
~~~

In `panelregeln` (panel rules), `schweregrad` sets severity and `kritisch` means critical. Each entry in `filmgrenzen` (frame limits) gives a frame, a metric (`merkmal`, here `grauwert` for grayscale level) and an allowed range (`bereich`).

The default film reviewers are `film-editor` and `motion`. For stills they are `art-director` and `realism`. Override the list with `reviewers`. Assign a named reviewer to a profile under `rollenprofile`, for example `{"Detail check":"verifier"}`. Additional profiles include `detail` and `verifier`. A verifier checks only the agreed visible feature. Each role runs its own model process. You can also choose your own reviewer names.

Set `filmregion` to the same normalized crop for every image as x, y, width and height. For each sampled frame, the report gives mean grayscale level and mean absolute RGB change from the preceding sampled frame on a 0–255 scale. It measures the reduced crop before labels are added. Missing a frame limit sets the criterion score to zero and records the discrepancy. The first frame has no previous RGB measurement.

For a criterion fully defined by these numbers, add `"filmwertung":"messung"` (score by measurement) to its rule. The reference must then also meet the limits. The tool applies the measurement decision to every candidate and identifies these criteria in `reine_messkriterien`. The same objective reading repeated on both review sheets counts as one piece of evidence. A measurement-only round contains no image-model judgments.

## Check an indicator and its intended replacement throughout the film

~~~powershell
python "$skill/scripts/cgipruefung.py" materialfilm.mkv merkmale.json arbeit/filmcheck --breite 640 --verbindlich
~~~

This example checks whether a high-contrast pattern repeats exactly every eight pixels and whether there is visible local variation in its place.

~~~json
{"regeln":[{"name":"Repeated texture tile and visible variation","region":[0,0,1,1],
 "indiz":{"messungen":[{"merkmal":"periodenabweichung","versatz_px":[8,0],"bereich":[0,1]},
                       {"merkmal":"kontrast","bereich":[10,125]}]},
 "ersatz":{"messungen":[{"merkmal":"periodenabweichung","versatz_px":[8,0],"bereich":[10,255]},
                        {"merkmal":"kontrast","bereich":[10,125]}]}}]}
~~~

The command also accepts a single photo or render. For a film it inspects **every decoded frame**. Each rule (`regeln`) defines an indicator (`indiz`) worth investigating for this visual brief. Repetition can be desirable in a grid. The project specifies what should be visible. The report distinguishes an indicator that has been removed from a replacement feature that is still missing. It groups consecutive hits of the same type by first and last frame and timestamp.

For the indicator and its replacement (`ersatz`), enter either a yes/no question in `frage` or a list of measurements (`messungen`) that must all pass. Visual questions, such as “Can you see individual offset strands of the weave in the seat?”, require the local image model. An unclear answer triggers a recheck. For many different frames, visual questions can take considerably longer than pixel measurements. The tool can reuse an answer within a run if the visible crop pixels are exactly identical.

The metrics are mean brightness (`helligkeit`), standard deviation of brightness (`kontrast`), mean difference between adjacent brightness samples (`kantenmittel`) and mean absolute grayscale difference over the overlapping area at a specified pixel offset (`periodenabweichung`, with `versatz_px`). These use the 8-bit scale. `hellclip_anteil` and `dunkelclip_anteil` are fractions from 0 to 1 with grayscale levels at least 250 or at most 5, respectively. The maximum analysis width (`--breite`) and aspect ratio determine pixel dimensions. The report gives actual image dimensions and individual findings by crop. With `--verbindlich`, any flagged interval or unresolved visual question gives exit code 2.

## Determine the next review step

~~~powershell
python "$skill/scripts/kritikfolge.py" folge.json arbeit/korrektur.json --verbindlich
~~~

~~~json
{"runden":[{"bericht":"runde1/befund.json","kandidat":"Blockout"},
           {"bericht":"runde2/befund.json","kandidat":"Revision"}],
 "kalibrierung":[
    {"bericht":"kontrollen/befund.json","kandidat":"Visible grid","soll":{"Seat grid visible":"erfüllt"}},
    {"bericht":"kontrollen/befund.json","kandidat":"Smooth panel","soll":{"Seat grid visible":"verfehlt"}}],
 "obergrenzen":{"Seat grid visible":1},"aenderungstoleranz":0}
~~~

List the rounds in `runden` with their report (`bericht`) and candidate (`kandidat`). The sequence uses absolute panel assessments from earlier runs. To compare rounds, match the reference, criteria, minimum scores, model, reviewer roles and crops. The report identifies changed findings and the next correction. It ranks missed features first by agreed severity, then by distance from the required score. With `obergrenzen` (score caps), a failed requirement can limit the combined score on the local 0–3 scale. The overall score remains open when evidence is unclear. A high average cannot override a failed mandatory check.

For optional calibration (`kalibrierung`), define beforehand which features independent control samples must show or lack. Enter the expected outcome in `soll` as `erfüllt` (met) or `verfehlt` (missed). Calibration checks each role against a positive and a negative control for each criterion. Missing controls and incorrect judgments remain visible and require a calibration recheck.

If two different revisions have the same unresolved findings and no role score changes beyond `aenderungstoleranz` (change tolerance), the tool reports “Kein belegter Fortschritt” (no demonstrated progress). It distinguishes this from a repeated check of identical files and from disagreement between reviewers. “Pflichtmerkmale erfüllt” (required features met) applies to the named image criteria. The person responsible decides historical attribution and artistic approval.
