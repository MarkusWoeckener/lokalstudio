# Find recordings and edit music

[Set up PowerShell in your project folder](../../SKILL.md#set-up-the-specialist-examples).

## Import openly licensed recordings

The search queries Wikimedia Commons for audio without requiring an account and reads creator and license information from each file record. Results must have an explicit supported version of CC0, CC BY or CC BY-SA and a creator or attribution entry. Each result gives the license version and a permanent link to the record. A search uses the catalog entries it returns. Try a more specific name or another language to find additional recordings.

~~~powershell
python "$skill/scripts/run_tool.py" audio-workshop search-sources "bell" --count 15
python "$skill/scripts/run_tool.py" audio-workshop import-source 131738450 arbeit/ton/glocke
python "$skill/scripts/run_tool.py" audio-workshop search arbeit/ton Winsen
~~~

`search-sources` searches the catalog, `--count` limits the number of results, `import-source` imports a recording by page ID and `search` searches locally. During import, the tool fetches the metadata again, checks the size and original file checksum and saves the original plus a 48 kHz WAV for the sound plan. The folder contains the WAV checksum and full license metadata in `quelle.json`, ready-to-copy attribution in `Credits.txt` and a CSV for loudness mastering. Local search matches title, creator and license. Include the recording folder and its source record when handing off an edit. On publication, account for attribution, changes and any share-alike terms. [Example Commons recording](https://commons.wikimedia.org/wiki/File:Klang_der_Glocke_des_Schlosses_Winsen.ogg) · [MediaWiki file information](https://www.mediawiki.org/wiki/API:Imageinfo)

## Cut and reorder sections on bar lines

~~~powershell
python "$skill/scripts/run_tool.py" audio-workshop import-source 32653203 arbeit/ton/schlagzeug
python "$skill/scripts/run_tool.py" audio-workshop arrangement arbeit/ton/schlagzeug/aufnahme.wav arbeit/musik --bars 4:4 1:1 5:6
~~~

Bar numbers start at 1 and ranges are inclusive. List the ranges after `--bars` (bars) in playback order. This example plays bar 4, then bar 1, then bars 5 and 6. The tool measures onsets and looks for an appropriate onset at each requested section boundary. The file ending can serve as the final boundary if it falls on the bar grid. By default, each section has a 4 ms fade at each end. Duration and cut positions are preserved. `arrangement.wav` contains the edit. `schnitt.json` lists every source and destination boundary in samples at 48 kHz.

The default is 4/4 time with the first detected beat treated as beat one. For a pickup or to resolve a half- or double-tempo reading, set `--downbeat` (time of beat one in seconds), `--beats-per-bar` (beats per bar) and `--bpm`. For instance, use `--downbeat 0.5 --beats-per-bar 3 --bpm 96` for a piece in three with a pickup. A missing bar boundary raises an error. Free rubato or substantial tempo changes require a tempo for each section or a manual edit.

## Detect effects cut short

The `mix` command warns when an effect extends beyond the film’s end. In `spuren.json`, `warnungen` (warnings) gives the track, its start time and exactly how many seconds and samples were cut off. The output mix has the duration specified in the plan. To avoid an unintended cutoff, start the sound earlier, use a shorter recording or adjust the film duration.
