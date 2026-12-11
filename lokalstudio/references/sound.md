# Film sound: mixing, mastering and recordings

[Set up your project folder](../SKILL.md#set-up-the-specialist-examples).

## Import openly licensed recordings

The search queries Wikimedia Commons for audio without requiring an account and reads creator and license information from each file record. Results must have an explicit supported version of CC0, CC BY or CC BY-SA and a creator or attribution entry. Each result gives the license version and a permanent link to the record. A search uses the catalog entries it returns. Try a more specific name or another language to find additional recordings.

~~~powershell
python "$skill/scripts/run_tool.py" audio-workshop search-sources "bell" --count 15
python "$skill/scripts/run_tool.py" audio-workshop import-source 131738450 work/ton/glocke
python "$skill/scripts/run_tool.py" audio-workshop search work/ton Winsen
~~~

`search-sources` searches the catalog, `--count` limits the number of results, `import-source` imports a recording by page ID and `search` searches locally. During import, the tool fetches the metadata again, checks the size and original file checksum and saves the original plus a 48 kHz WAV for the sound plan. The folder contains the WAV checksum and full license metadata in `source.json`, ready-to-copy attribution in `Credits.txt` and a CSV for loudness mastering. Local search matches title, creator and license. Include the recording folder and its source record when handing off an edit. On publication, account for attribution, changes and any share-alike terms. [Example Commons recording](https://commons.wikimedia.org/wiki/File:Klang_der_Glocke_des_Schlosses_Winsen.ogg) · [MediaWiki file information](https://www.mediawiki.org/wiki/API:Imageinfo)

## Cut and reorder sections on bar lines

~~~powershell
python "$skill/scripts/run_tool.py" audio-workshop import-source 32653203 work/ton/schlagzeug
python "$skill/scripts/run_tool.py" audio-workshop arrangement work/ton/schlagzeug/aufnahme.wav work/musik --bars 4:4 1:1 5:6
~~~

Bar numbers start at 1 and ranges are inclusive. List the ranges after `--bars` (bars) in playback order. This example plays bar 4, then bar 1, then bars 5 and 6. The tool measures onsets and looks for an appropriate onset at each requested section boundary. The file ending can serve as the final boundary if it falls on the bar grid. By default, each section has a 4 ms fade at each end. Duration and cut positions are preserved. `arrangement.wav` contains the edit. `cut.json` lists every source and destination boundary in samples at 48 kHz.

The default is 4/4 time with the first detected beat treated as beat one. For a pickup or to resolve a half- or double-tempo reading, set `--downbeat` (time of beat one in seconds), `--beats-per-bar` (beats per bar) and `--bpm`. For instance, use `--downbeat 0.5 --beats-per-bar 3 --bpm 96` for a piece in three with a pickup. A missing bar boundary raises an error. Free rubato or substantial tempo changes require a tempo for each section or a manual edit.

## Detect effects cut short

The `mix` command warns when an effect extends beyond the film’s end. In `spuren.json`, `warnungen` (warnings) gives the track, its start time and exactly how many seconds and samples were cut off. The output mix has the duration specified in the plan. To avoid an unintended cutoff, start the sound earlier, use a shorter recording or adjust the film duration.

## Film sound and final checks

In a fresh project, generate the source WAVs, copy the bundled cue plan beside the bank and then mix. Choose a fresh `audio` folder. Paths inside the plan are relative to the plan file.

~~~powershell
python -B "$skill/scripts/audio_workshop.py" bank audio/bank
if ($LASTEXITCODE -ne 0) { throw "Sound bank preparation failed." }
Copy-Item -LiteralPath "$skill/templates/atelier/audio.json" -Destination audio/plan.json -ErrorAction Stop
python -B "$skill/scripts/audio_workshop.py" mix audio/plan.json audio/stems
~~~

The example writes a two-second stereo mix to `audio/stems/mix.wav` and separate Wind, Drive and Contact tracks. Set `duration` and each cue's `start` in seconds. Each cue names its source `file` and output `track`. Use `db` for level, `distance_m` for distance and `pan` or `end_pan` for stereo positions from −1 to +1.

For a separate music, speech or film check, supply your own recordings and rendered film.

~~~powershell
python "$skill/scripts/run_tool.py" audio-workshop beats musik.wav --cut 1.0 1.5
python "$skill/scripts/run_tool.py" audio-workshop excerpt musik.wav work/ausschnitt.wav --duration 2 --cut 1.0 1.5
python "$skill/scripts/run_tool.py" audio-workshop speech sprachspur.wav filmmischung.wav
python "$skill/scripts/run_tool.py" film-check reference.mp4 film.mp4 work/filmcheck.json --cut-threshold 5 --require-audio
~~~

Listen to the WAV tracks individually. The report gives silence, peak levels and masking for each track. Beat detection uses measured onsets. Match the meter and phrase start to the music. STOI compares a clean, time-aligned speech recording with the mix. The package includes version 0.4.1 of the MIT-licensed Python implementation for offline use. [pystoi implementation and method](https://github.com/mpariente/pystoi)

The film check decodes video and audio. It compares dimensions, frame count, timestamps, duration, candidate cuts, frozen frames and measurable displacements on a 160 × 90 pixel analysis grid. It reports brightness, edge signal and possible technical issues for each shot. Calibrate the threshold against known cuts in the reference film. Inspect the relevant frames for dissolves, camera rotation, parallax and intentionally abrupt transitions. Technical deviations return exit code 2.

## Mix for position and distance

Use local WAV files or another audio format that FFmpeg can read. Enter effects, music or dialogue under `audio` in the edit plan. The entry below plays `schritt.wav` after 0.5 seconds with a 6 dB level reduction. Entries may overlap.

```json
[{"file": "ton/schritt.wav", "at": 0.5, "gain_db": -6}]
```

The mixer resamples to 48 kHz, sums the tracks, limits peaks and stops at the final film frame. Edit the source beforehand if a long sound needs its own fade. Listen to dialogue against music and effects to check intelligibility. You can also measure loudness and peak level in the terminal.

Set `"pan": -1` for left, `1` for right or `0` for center. `"distance_m": 2` attenuates direct sound by about 6 dB compared with one meter. This models free-field attenuation. Use additional recordings or processing for reflections and reverberation. For loudness mastering and the source log, see the [film workshop](film-workshop.md).

```powershell
ffmpeg -hide_banner -i film.mp4 -vn -af ebur128=peak=true -f null -
```

FFmpeg is found on the executable search path or through `LOKALSTUDIO_FFMPEG`. Retain the frames and original audio as lossless working sources.

## Master audio locally and document the sources

```powershell
python "$skill/scripts/run_tool.py" production master work/mischung.wav --sources work/dreh/audioquellen.csv --lufs -23 --true-peak -1 --output work/master
```

For every source in the finished mix, record its file, origin, creator, license or own-recording status, evidence and edits in the CSV. Record any uncertainty about origin. Check rights separately from the source log.

The first FFmpeg pass measures integrated loudness and true peak. The second uses those measurements to write `master.wav` as 24-bit PCM at 48 kHz. The tool then measures the output again. `mastering.json` records the measured values, chosen targets and the linear or dynamic method actually used. Choose targets for the intended outlet and listen for speech intelligibility.

These workflows use free software and local files. [FFmpeg filters for scene analysis and loudness](https://ffmpeg.org/ffmpeg-filters.html) · [Blender manual on packed data](https://docs.blender.org/manual/en/latest/files/blend/packed_data.html)
