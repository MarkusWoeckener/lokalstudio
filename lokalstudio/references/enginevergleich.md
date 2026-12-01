# Eine Zwischensequenz für Unity und Unreal

Zwei Figuren geben eine goldene Kugel weiter. Die linke Hand erreicht sie in Bild 13. Die Bewegung ruht bis einschließlich Bild 18. Anschließend bewegt sich die Kugel nach rechts, die Kamera federt seitlich zurück und bei Bild 28 folgt eine zweite Einstellung. Der Film dauert zwei Sekunden bei 24 Bildern pro Sekunde. Beide Engines lesen dieselben Figurenmaße, Bewegungsschlüssel und Kameradaten.

## Eigene Testprojekte erzeugen

Unter Windows werden ein lokal betriebsbereiter Unity-Editor mit Windows-Build-Support bzw. Unreal Editor mit Movie Render Queue, FFmpeg und Python 3 benötigt. Für die gerillte Requisite kommt Blender hinzu. Die folgenden PowerShell-Befehle laufen im Lokalstudio-Paketverzeichnis. Alle Projektverzeichnisse und der FBX-Zielpfad müssen neu sein. Jeder Aufruf schreibt ein unabhängiges Projekt, eine Bildfolge, den Ton und die fertige MP4-Datei.

```powershell
$ffmpeg = (Get-Command ffmpeg -ErrorAction Stop).Source
$unreal = (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source
$blender = (Get-Command blender -ErrorAction Stop).Source
& $blender -b --factory-startup -P scripts/engine_ball_blender.py -- Kugel.fbx
python scripts/engine_encounter.py unity UnityFilm --prop Kugel.fbx --ffmpeg $ffmpeg
python scripts/engine_encounter.py unreal UnrealFilm --editor $unreal --prop Kugel.fbx --ffmpeg $ffmpeg
python scripts/engine_verify.py --unity UnityFilm --unreal UnrealFilm --ffmpeg $ffmpeg
```

Unity erzeugt einen eigenständigen Windows-Player unter `Player/Encounter.exe`. Zum Weitergeben wird der gesamte Ordner `Player` benötigt. Bei manuellem Start zeigt er die Sequenz als Schleife. Der automatische Bildtest startet diesen Player auf einem eigenen, unsichtbaren Windows-Desktop. Unreal erzeugt die Map `/Game/Film/Set`, die editierbare Level Sequence `/Game/Film/Clip` und das MRQ-Preset `/Game/Film/PNG`. Die Unreal-Aufnahme verwendet ebenfalls einen eigenen Windows-Desktop. Der produktive Editor bleibt bei beiden Abläufen frei.

## Szene anpassen

`score.json` enthält die gemeinsamen Positionen in Metern in der Reihenfolge rechts, Tiefe, Höhe. Die zwei Kameras haben jeweils Position, Ziel, vertikalen Bildwinkel und erstes Bild. Die seitliche Kamerareaktion steht unter `reaction`. Eine abgewandelte Datei lässt sich beiden Aufrufen mit `--score MeinFilm.json` übergeben. `--prop` unterstützt eine zentrierte statische FBX-Requisite mit einem Meter Durchmesser für das Objekt `Ball`. Ohne diese Option verwenden die Engines eine eingebaute Kugel.

Der Kontaktton entsteht lokal per Synthese und liegt als WAV und als Tonspur im fertigen Film vor. Unity lädt ihn als AudioClip, Unreal als SoundWave auf einer Sequencer-Tonspur. Die MP4-Fassung mischt die getaktete WAV mit FFmpeg zu den Engine-Bildern. Die Abnahme misst den Toneinsatz aus der decodierten AAC-Spur. Die Wiedergabe über Lautsprecher gehört nicht zum Messverfahren.

## Messung

`engine_verify.py` verwendet Pillow und NumPy. Für die mitgelieferte Studie prüft es alle 48 PNGs und decodiert anschließend jeden Film. Es misst die Handbewegung, die Bildruhe während des Kontakts, die Verschiebung der goldenen Kugel, die Kamerareaktion am unbewegten Kopf der linken Figur und den Wechsel auf die zweite Kamera. Einige Pixel können in Unreal trotz ruhender Figuren zwischen Einzelbildern durch die Bildberechnung wechseln. Die Abnahme gestattet höchstens 25 von 230.400 Pixeln mit einer Kanalabweichung über acht Stufen während der Kontaktpause. Der Test ist auf diese Studie abgestimmt.
