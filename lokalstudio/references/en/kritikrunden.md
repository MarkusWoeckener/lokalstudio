# Film critique, CGI indicators and revision rounds

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Review cuts and movement

In the normal blind-review manifest, set `film_frames` to two to eight increasing, zero-based frame indices. The reference and every candidate must include these frames. The local image reviewer sees a sheet arranged in reading order with the actual presentation times for each version. It can describe changes in the chosen crop and the visible sequence. Watch the film at playback speed to judge the fluidity of motion.

~~~json
{"reference":"vorlage.mp4","candidates":{"Draft":"film.mp4"},"film_frames":[0,2,5,7],
 "criteria":["The scene begins with a visible image and ends in black."],
 "panel_rules":{"The scene begins with a visible image and ends in black.":{"minimum":3,"severity":"critical",
    "film_limits":[{"frame":0,"metric":"grayscale","range":[15,220]},
                   {"frame":7,"metric":"grayscale","range":[0,2]}]}}}
~~~

~~~powershell
python "$skill/scripts/run_tool.py" image-direction panel filmplan.json work/filmkritik --binding
~~~

In `panel_rules` (panel rules), `severity` sets severity and `critical` means critical. Each entry in `film_limits` (frame limits) gives a frame, a metric (`metric`, here `grayscale` for grayscale level) and an allowed range (`range`).

The default film reviewers are `film-editor` and `motion`. For stills they are `art-director` and `realism`. Override the list with `reviewers`. Assign a named reviewer to a profile under `role_profiles`, for example `{"Detail check":"verifier"}`. Additional profiles include `detail` and `verifier`. A verifier checks only the agreed visible feature. Each role runs its own model process. You can also choose your own reviewer names.

Set `film_region` to the same normalized crop for every image as x, y, width and height. For each sampled frame, the report gives mean grayscale level and mean absolute RGB change from the preceding sampled frame on a 0–255 scale. It measures the reduced crop before labels are added. Missing a frame limit sets the criterion score to zero and records the discrepancy. The first frame has no previous RGB measurement.

For a criterion fully defined by these numbers, add `"film_scoring":"measurement"` (score by measurement) to its rule. The reference must then also meet the limits. The tool applies the measurement decision to every candidate and identifies these criteria in `measurement_only_criteria`. The same objective reading repeated on both review sheets counts as one piece of evidence. A measurement-only round contains no image-model judgments.

## Check an indicator and its intended replacement throughout the film

~~~powershell
python "$skill/scripts/run_tool.py" cgi-review materialfilm.mkv merkmale.json work/filmcheck --width 640 --binding
~~~

This example checks whether a high-contrast pattern repeats exactly every eight pixels and whether there is visible local variation in its place.

~~~json
{"rules":[{"name":"Repeated texture tile and visible variation","region":[0,0,1,1],
 "indicator":{"measurements":[{"metric":"period_error","offset_px":[8,0],"range":[0,1]},
                       {"metric":"contrast","range":[10,125]}]},
 "replacement":{"measurements":[{"metric":"period_error","offset_px":[8,0],"range":[10,255]},
                        {"metric":"contrast","range":[10,125]}]}}]}
~~~

The command also accepts a single photo or render. For a film it inspects **every decoded frame**. Each rule (`rules`) defines an indicator (`indicator`) worth investigating for this visual brief. Repetition can be desirable in a grid. The project specifies what should be visible. The report distinguishes an indicator that has been removed from a replacement feature that is still missing. It groups consecutive hits of the same type by first and last frame and timestamp.

For the indicator and its replacement (`replacement`), enter either a yes/no question in `question` or a list of measurements (`measurements`) that must all pass. Visual questions, such as “Can you see individual offset strands of the weave in the seat?”, require the local image model. An unclear answer triggers a recheck. For many different frames, visual questions can take considerably longer than pixel measurements. The tool can reuse an answer within a run if the visible crop pixels are exactly identical.

The metrics are mean brightness (`brightness`), standard deviation of brightness (`contrast`), mean difference between adjacent brightness samples (`mean_edge`) and mean absolute grayscale difference over the overlapping area at a specified pixel offset (`period_error`, with `offset_px`). These use the 8-bit scale. `light_clipping` and `dark_clipping` are fractions from 0 to 1 with grayscale levels at least 250 or at most 5, respectively. The maximum analysis width (`--width`) and aspect ratio determine pixel dimensions. The report gives actual image dimensions and individual findings by crop. With `--binding`, any flagged interval or unresolved visual question gives exit code 2.

## Determine the next review step

~~~powershell
python "$skill/scripts/run_tool.py" review-rounds folge.json work/korrektur.json --binding
~~~

~~~json
{"rounds":[{"report":"runde1/findings.json","candidate":"Blockout"},
           {"report":"runde2/findings.json","candidate":"Revision"}],
 "calibration":[
    {"report":"kontrollen/findings.json","candidate":"Visible grid","expected":{"Seat grid visible":"passed"}},
    {"report":"kontrollen/findings.json","candidate":"Smooth panel","expected":{"Seat grid visible":"failed"}}],
 "upper_limits":{"Seat grid visible":1},"change_tolerance":0}
~~~

List the rounds in `rounds` with their report (`report`) and candidate (`candidate`). The sequence uses absolute panel assessments from earlier runs. To compare rounds, match the reference, criteria, minimum scores, model, reviewer roles and crops. The report identifies changed findings and the next correction. It ranks missed features first by agreed severity, then by distance from the required score. With `upper_limits` (score caps), a failed requirement can limit the combined score on the local 0–3 scale. The overall score remains open when evidence is unclear. A high average cannot override a failed mandatory check.

For optional calibration (`calibration`), define beforehand which features independent control samples must show or lack. Enter the expected outcome in `expected` as `passed` or `failed`. Calibration checks each role against a positive and a negative control for each criterion. Missing controls and incorrect judgments remain visible and require a calibration recheck.

If two different revisions have the same unresolved findings and no role score changes beyond `change_tolerance` (change tolerance), the tool reports the decision `no_measurable_progress`. It distinguishes this from a repeated check of identical files (`same_revision_measured_again`) and from disagreement between reviewers (`recheck_panel_conflict`). The decision `required_features_passed` applies to the named image criteria. The person responsible decides historical attribution and artistic approval.
