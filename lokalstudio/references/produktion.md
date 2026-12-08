# Produktion und Film

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Produktionsplanung

Halte Motiv, Verwendungszweck, erforderliche Kameras, Bildformat, Laufzeit und das entscheidende Abnahmekriterium beim Projekt fest. Bei einer Maßprüfung eine orthografische Kontrollansicht ergänzen. Bei einer Kamerafahrt Start, Mitte und Ende ausgeben. Übernimm freigegebene Geometrie aus der Projektdatei. Prüfe spekulative Änderungen zuerst in einer Kopie oder einer eigenen Variante.

Kläre mit einem Einzelbild die teuerste offene Frage. Bei einer Gewölbeszene kann das die Lesbarkeit der Fugen bei der vorgesehenen Brennweite sein. Für den späteren Vergleich bleiben Kamera, Belichtung, Farbtransformation und Ausgabegröße gleich. Die Datei `frames.json` jeder fertigen Blender-Bildfolge verzeichnet unter anderem Ursprungsdatei, Bildbereich, Bildrate und Blender-Version.

## Blender-Film

Die mitgelieferte Szene zeigt einen gemauerten Bogen als frei konstruierte Geometriestudie. Das Ausgangsskript baut Keilsteine, Pfeiler, Boden und Hintergrund als eigene Meshobjekte; die Kamera fährt über drei Sekunden bei 24 Bildern/s. Die Szene bleibt als normale Blender-Datei bearbeitbar. Für einen eigenen Film genügt eine eigene Datei mit aktiver Kamera.

```powershell
python "$skill/scripts/studio.py" example arbeit/bogen.blend --roughness 0.7 --mist 0.008
python "$skill/scripts/studio.py" render arbeit/bogen.blend arbeit/testbild --start 36 --end 36 --scale 50 --samples 4
python "$skill/scripts/studio.py" render arbeit/bogen.blend arbeit/bilder
```

`--scale` ist der Prozentwert der in der Szene gespeicherten Auflösung. `--samples` überschreibt die Cycles-Abtastung für diesen Lauf. Ohne diese Optionen gelten die gespeicherten Qualitätswerte. Jeder Aufruf erwartet ein neues Ziel. Ein abgebrochener Lauf erscheint dadurch nicht als fertige Bildfolge. Externe Texturen oder verknüpfte Bibliotheken einer eigenen Szene müssen lokal erreichbar sein.

### Herkunft eines Abnahmesatzes prüfen

`studio.py render` schreibt für jedes PNG den Modell- und Bildhash (SHA-256), Frame, Kamera und die beim Rendern aktivierten Geometrieobjekte in `frames.json`. Bei `studio.py views`, der Fotokamera und dem Rundblick stehen die Nachweise in `ansichten.json`. Zum Wiederverwenden die Einzelbilder zusammen mit ihrem Renderbericht aufbewahren.

Der Auftrag benennt die erwartete Modelldatei und jede Ansicht. Pfade gelten relativ zum Auftrag. In `required_parts` und `excluded_parts` stehen die exakten Blender-Objektnamen der für diese Ansicht geforderten und ausgeschlossenen Teile. Beide Listen sind optional.

```json
{
  "model": "gehaeuse.blend",
  "views": [
    {"name": "Außenansicht", "render": "bilder/frame-000001.png",
     "required_parts": ["Deckel"], "excluded_parts": ["Schnittmodell"]},
    {"name": "Schnitt", "render": "detail/ansicht-01.png",
     "required_parts": ["Schnittmodell"], "excluded_parts": ["Deckel"]}
  ]
}
```

```powershell
python "$skill/scripts/abnahme.py" rendersatz arbeit/auftrag.json arbeit/geprueft --tafel
```

Der Befehl vergleicht alle Einzelbilder mit der angegebenen Modellfassung und prüft den Zustand je Ansicht. Bei Erfolg entsteht `pruefsatz.json`. Mit `--tafel` entsteht zusätzlich `Tafel.jpg` aus genau den geprüften Bilddaten in Auftragsreihenfolge. Ein Fehler benennt das Bild und sperrt die Ausgabe. Ältere Bilder ohne Rendernachweis müssen für diese Prüfung neu gerendert werden. Im vorhandenen Fotoregister von `abnahme.py ansichten` aktiviert `model` dieselbe Prüfung zusätzlich zum Kameravergleich.

Ein bestätigter `pruefsatz.json` lässt sich als Auftrag erneut prüfen, solange die dort verzeichneten Einzelbilder und Renderberichte erreichbar sind. Die Objektliste erfasst Geometrieinstanzen in den ausgewerteten Render-Layern einschließlich animierter Schaltzustände, Sammlungsausschlüssen und der Kamerasichtbarkeit in Cycles. Ob ein aktives Teil im Bildausschnitt erkennbar oder verdeckt ist, entscheidet die Bildprüfung. Der Modellhash bezieht sich auf die geöffnete `.blend`. Separat gespeicherte Bibliotheken und Texturen sind eigene Quellen.

## Kamera und Schnitt

In Blender entscheidet die aktive Kamera über die Ausgabe. Für mehrere Kameras in einer Szene lassen sich Kameras an Zeitmarker binden. Bei getrennten Einstellungen können mehrere Bildordner in einem Schnittplan zusammenlaufen. Gerenderte Perspektive und Bewegungsrichtung an den beiden Bildern unmittelbar vor und nach dem Schnitt vergleichen. Bei einer durchgehenden Fahrt Abstand und Blickrichtung zum Motiv an Anfang, Mitte und Ende prüfen.

Speichere etwa neben dem Ordner `bilder` eine Datei `schnitt.json`. Relative Pfade beziehen sich auf den Speicherort des Plans. `start` und `end` sind die ursprünglichen Blender-Bildnummern und beide eingeschlossen. Ohne diese Felder wird die gesamte Bildfolge übernommen.

```json
{
  "fps": 24,
  "shots": [
    {"frames": "bilder", "start": 1, "end": 24},
    {"frames": "bilder", "start": 49, "end": 72}
  ],
  "audio": []
}
```

```powershell
python "$skill/scripts/studio.py" cut arbeit/schnitt.json arbeit/film.mp4
```

Dieses Beispiel ergibt zwei Sekunden. Das Werkzeug prüft beim Zusammenfügen jedes Bild, den Bereich, die einheitliche Bildrate und die Abmessungen. Die Ausgabe ist H.264 mit optionalem AAC-Ton.

Auch PNG-Bildfolgen aus Unreal oder dem Web-Renderer können direkt in den Schnitt. Gib dafür Dateimuster, erste und letzte Bildnummer an. Bei externen Reihen die Bildrate vom erzeugenden Projekt übernehmen, da PNG diese Information nicht enthält. Für Unreal-Dateien von `probe_0000.png` bis `probe_0003.png` lautet der Eintrag bei `shots` wie folgt.

```json
[{"frames": "renders", "pattern": "probe_{frame:04d}.png", "start": 0, "end": 3}]
```

Für die Web-Bildfolge lautet das Muster `{frame:06d}.png`. Anfang und Ende im Plan beziehen sich immer auf die Dateinummern.

Für eine lokale Farbkorrektur akzeptiert der Schnittplan einen optionalen Abschnitt `grade`. `saturation: 0` ergibt eine Graufassung. `contrast`, `gamma` und `saturation` haben den Neutralwert 1, `brightness` den Neutralwert 0. Eine lokale 3D-LUT (`"lut": "look.cube"`) wird vor diesen Reglern angewandt. Die LUT muss zum Farbraum der bereits gerenderten PNGs passen. Originalpixel bleiben in der Bildfolge erhalten.

## Filmton

Verwende lokale WAV-Dateien oder andere von FFmpeg lesbare Tonquellen. Trage Geräusche, Musik oder Sprache im Schnittplan bei `audio` ein. Der folgende Eintrag spielt `schritt.wav` nach 0,5 Sekunden mit einer Pegelabsenkung von 6 dB. Mehrere Einträge dürfen sich überlagern.

```json
[{"file": "ton/schritt.wav", "at": 0.5, "gain_db": -6}]
```

Der Mischer gleicht die Abtastraten auf 48 kHz an, summiert die Spuren, begrenzt Spitzen und endet am letzten Filmbild. Für lange Geräusche mit eigener Ausblendung die Quelldatei vorher bearbeiten. Bei Dialog den Geräuscheinsatz und die Musik gegen die Sprachverständlichkeit abhören. Messwerte über Lautheit und Spitzenpegel lassen sich zusätzlich im Terminal ausgeben.

Mit `"pan": -1` wird der Ton links, mit `1` rechts und mit `0` mittig platziert. `"distance_m": 2` senkt den Direktschall gegenüber einem Meter um rund 6 dB ab. Das Modell bildet die Pegelabnahme im Freifeld ab. Reflexionen oder Raumhall benötigen eigene Aufnahmen oder eine gesonderte Bearbeitung. Für Lautheitsmastering und Quellenprotokoll siehe [Filmwerkstatt](filmwerkstatt.md).

```powershell
ffmpeg -hide_banner -i film.mp4 -vn -af ebur128=peak=true -f null -
```

FFmpeg wird über den Suchpfad oder `LOKALSTUDIO_FFMPEG` gefunden. Die Bildfolge und Originaltondateien bleiben als verlustfreie Arbeitsgrundlage erhalten.
