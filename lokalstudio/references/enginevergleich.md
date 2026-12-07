# Eine Zwischensequenz für Unity und Unreal

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten).

Zwei Figuren geben eine goldene Kugel weiter. Die linke Hand erreicht sie in Bild 13. Die Bewegung ruht bis einschließlich Bild 18. Anschließend bewegt sich die Kugel nach rechts, die Kamera federt seitlich zurück und bei Bild 28 folgt eine zweite Einstellung. Der Film dauert zwei Sekunden bei 24 Bildern pro Sekunde. Beide Engines lesen dieselben Figurenmaße, Bewegungsschlüssel und Kameradaten.

## Eigene Testprojekte erzeugen

Unter Windows werden ein lokal betriebsbereiter Unity-Editor mit Windows-Build-Support bzw. Unreal Editor mit Movie Render Queue, FFmpeg und Python 3 benötigt. Für die gerillte Requisite kommt Blender hinzu. Alle Projektverzeichnisse und der FBX-Zielpfad müssen neu sein. Jeder Aufruf schreibt ein unabhängiges Projekt, eine Bildfolge, den Ton und die fertige MP4-Datei.

```powershell
$ffmpeg = (Get-Command ffmpeg -ErrorAction Stop).Source
$unreal = (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source
$blender = (Get-Command blender -ErrorAction Stop).Source
& $blender -b --factory-startup -P "$skill/scripts/engine_ball_blender.py" -- Kugel.fbx
python "$skill/scripts/engine_encounter.py" unity UnityFilm --prop Kugel.fbx --ffmpeg $ffmpeg
python "$skill/scripts/engine_encounter.py" unreal UnrealFilm --editor $unreal --prop Kugel.fbx --ffmpeg $ffmpeg
python "$skill/scripts/engine_verify.py" --unity UnityFilm --unreal UnrealFilm --ffmpeg $ffmpeg
```

Unity erzeugt einen eigenständigen Windows-Player unter `Player/Encounter.exe`. Zum Weitergeben wird der gesamte Ordner `Player` benötigt. Bei manuellem Start zeigt er die Sequenz als Schleife. Der automatische Bildtest startet diesen Player auf einem eigenen, unsichtbaren Windows-Desktop. Unreal erzeugt die Map `/Game/Film/Set`, die editierbare Level Sequence `/Game/Film/Clip` und das MRQ-Preset `/Game/Film/PNG`. Die Unreal-Aufnahme verwendet ebenfalls einen eigenen Windows-Desktop. Der produktive Editor bleibt bei beiden Abläufen frei.

## Szene anpassen

`score.json` enthält die gemeinsamen Positionen in Metern in der Reihenfolge rechts, Tiefe, Höhe. Die zwei Kameras haben jeweils Position, Ziel, vertikalen Bildwinkel und erstes Bild. Die seitliche Kamerareaktion steht unter `reaction`. Eine abgewandelte Datei lässt sich beiden Aufrufen mit `--score MeinFilm.json` übergeben. `--prop` unterstützt eine zentrierte statische FBX-Requisite mit einem Meter Durchmesser für das Objekt `Ball`. Ohne diese Option verwenden die Engines eine eingebaute Kugel.

Der Kontaktton entsteht lokal per Synthese und liegt als WAV und als Tonspur im fertigen Film vor. Unity lädt ihn als AudioClip, Unreal als SoundWave auf einer Sequencer-Tonspur. Die MP4-Fassung mischt die getaktete WAV mit FFmpeg zu den Engine-Bildern. Die Abnahme misst den Toneinsatz aus der decodierten AAC-Spur. Die Wiedergabe über Lautsprecher gehört nicht zum Messverfahren.

## Ein Asset in der gespeicherten Szene ersetzen

1. Das betroffene Merkmal vor dem Austausch in der vollständigen Szene aufnehmen. Szenenfassung, Kamerapose und Brennweite, Ausschnitt, Auflösung, Licht und Belichtung zum Bild festhalten. Bei Animationen auch Bildnummer oder Zeitpunkt angeben.
2. Das Quellmodell im Modellierungsprogramm erneut öffnen. Das geänderte Merkmal nach Anwendung von Modifikatoren und Transformationen in Projekteinheiten messen. Enthält der Export weitere Objekte, die vom Export berührten Eigenschaften mit der Ausgangsfassung vergleichen, etwa Geometrie, Transformation oder Materialslots.
3. Die Änderung importieren, die Zielszene speichern und neu öffnen. An der eingebauten Instanz das tatsächlich verwendete Mesh und das Material der betroffenen Fläche einschließlich etwaiger Überschreibungen prüfen. Die ursprüngliche Aufnahme wiederholen und daran Merkmal, Materialwirkung und Sichtbarkeit im Umfeld beurteilen.

**Gehäuseriegel.** Der Riegel auf der elfenbeinfarbenen Frontplatte war in der ursprünglichen Blender-Datei 22 cm und in der geänderten Datei 64 cm breit. Bei den fünf Gehäuseteilen blieben Eckpunkte, Abmessungen, Positionen und Materialien gleich. Beide gespeicherten GLB-Dateien wurden im [three.js-Viewer](web-engine.md) neu geladen. In der Endfassung verwendet die Instanz `Latch` das Mesh `LatchMesh` mit `Ochre`, die Frontplatte `Faceplate` das Material `Ivory`. Der breitere orangefarbene Riegel ist im selben Bildausschnitt von 960 × 540 Pixeln links der Mitte zu sehen.

[Ausgangsbild](examples/engine-check/before.png) · [Endfassung](examples/engine-check/after.png) · [GLB vorher](examples/engine-check/before.glb) · [GLB nachher](examples/engine-check/after.glb) · [Messwerte, Kamera und Dateiprüfsummen](examples/engine-check/inspection.json)

## Einen gemeldeten Spielerweg wiederholen

Speichere die Unreal-Karte und den Projektstand einschließlich seiner Assets. Der Ablauf braucht Windows, das Python Editor Script Plugin, einen lokalen Spieler und eine Spielfigur, die Bewegungseingaben verarbeitet. Übernimm Spielmodus, Kameraeinstellungen, Auflösung und Beleuchtung aus der Fehlermeldung.

1. Kopiere die [Routendatei](examples/gameplay-route/route.json). Trage unter `map` das Kartenpaket und unter `start` den Ursprung der Spielfigur in Weltzentimetern ein. `look` enthält Nick- und Gierwinkel des Controllers in Grad. Jeder Abschnitt hält den Bewegungsvektor `move` in Weltachsen (Länge 0 bis 1) und die Blickrichtung für `frames` Spielbilder. Für eine Pause ist der Vektor null. Erfasse bei Bedarf den Rückweg mit seiner eigenen Blickrichtung.
2. Starte die Aufnahme mit `unreal_route.py` und dem tatsächlichen Revisionsstand. Die Spielfigur durchläuft die Strecke mit ihrer eigenen Beschleunigung und Kollision. Der separate Spielprozess rendert auf einem geprüften, nicht angezeigten Desktop. Merke dir die Bildnummer des Fehlers. Wiederhole nach der Korrektur dieselbe Route und Auflösung in einem neuen Ausgabeordner.
3. Rufe `compare_routes.py` für beide Ordner mit `--frame` und der Fehlerbildnummer auf. Das Werkzeug prüft Bildhashes, Positionen von Figur und Kamera (1 cm), Drehung und Sichtfeld (0,1°) sowie die effektive Projektion. Bleibt die Figur während eines Bewegungsabschnitts stehen, meldet der Vergleich den betroffenen Abschnitt. Es erzeugt ein Vergleichsbild und ein Video des gesamten Wegs mit dem Ausgangszustand links. Beurteile daran den gemeldeten Fehler. [Vollständige Befehle](en/enginevergleich.md#replay-a-reported-gameplay-route)

Im Beispiel bleibt die rote Platte an beiden Endpunkten und in der Editoransicht unsichtbar. Im Spiel war sie vor der Korrektur auf Hin- und Rückweg sichtbar. Die Aufnahme nennt für jedes Bild die Spielerposition, Spielzeit, aktive Kamera und Blickrichtung. [Bild 7](examples/gameplay-route/checkpoint-00007.png) · [Vergleichsfilm](examples/gameplay-route/comparison.mp4) · [Editoransicht](examples/gameplay-route/editor.png)

## Messung

`engine_verify.py` verwendet Pillow und NumPy. Für die mitgelieferte Studie prüft es alle 48 PNGs und decodiert anschließend jeden Film. Es misst die Handbewegung, die Bildruhe während des Kontakts, die Verschiebung der goldenen Kugel, die Kamerareaktion am unbewegten Kopf der linken Figur und den Wechsel auf die zweite Kamera. Einige Pixel können in Unreal trotz ruhender Figuren zwischen Einzelbildern durch die Bildberechnung wechseln. Die Abnahme gestattet höchstens 25 von 230.400 Pixeln mit einer Kanalabweichung über acht Stufen während der Kontaktpause. Der Test ist auf diese Studie abgestimmt.
