# Lokalstudio bedienen

[English](USER-GUIDE.md)

Öffne den Projektordner mit den Ausgangsdateien. Nenne deinem Agenten das Material, die gewünschte Arbeit und woran du das Ergebnis beurteilen willst. Die [Werkzeugübersicht](WERKZEUGE.md) führt von typischen Aufgaben zum passenden Werkzeug. Für eigene Aufträge kannst du zum Beispiel schreiben:

> Nutze den Skill Lokalstudio. Vergleiche alt.png und neu.png. Beide zeigen dieselbe Kameraeinstellung. Lege die Bilder nebeneinander und nenne mir die gemessene Bildabweichung.

Für den Einstieg ohne eigenes Modell kannst du einen gemauerten Bogen als Beispiel erzeugen und rendern. Beide Beispiele setzen den installierten Skill, Python ab 3.11 mit Pillow und Blender voraus. [Installation](INSTALLATION.md)

## Auftrag an den Agenten

Öffne deinen Projektordner und gib diesen Auftrag ein:

> Nutze den Skill Lokalstudio. Erzeuge die mitgelieferte Bogen-Beispielszene als bogen.blend in einem neuen Unterordner meines Projekts. Rendere Bild 1 im Hintergrund mit 25 Prozent Auflösung und zwei Samples. Prüfe, ob das PNG mit 320 × 180 Pixeln lesbar ist, und gib mir den Pfad zur Szene und zum Bild.

## Derselbe Ablauf in PowerShell

Starte im Installationsordner, den der Installer ausgegeben hat. Das Beispiel schreibt in den neuen Ordner `Lokalstudio Probe` unter „Dokumente“. Wähle für einen weiteren Durchlauf einen freien Ordnernamen. Falls deine Installation einen anderen Python-Aufruf verwendet, ersetze `py -3.11`.

```powershell
$project = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Lokalstudio Probe'
py -3.11 scripts/studio.py example "$project\bogen.blend"
py -3.11 scripts/studio.py render "$project\bogen.blend" "$project\bilder" --start 1 --end 1 --scale 25 --samples 2
py -3.11 -c "from PIL import Image; import sys; im = Image.open(sys.argv[1]); im.load(); print(im.format, im.size)" "$project\bilder\frame-000001.png"
```

Die letzte Zeile meldet `PNG (320, 180)`. Im Projektordner findest du die bearbeitbare Szene `bogen.blend` und das Bild `bilder\frame-000001.png`. Die Datei `bilder\frames.json` nennt unter anderem Bildgröße, Renderzeit und Blender-Version.

Für eine eigene Blender-Szene setze beim Aufruf von `render` deren Pfad ein. Für einen Film rendere mehrere Bilder und übergib die Bildfolge mit einem Schnittplan an `cut`. Ein vollständiges Beispiel steht in der [Produktionsanleitung](lokalstudio/references/produktion.md). Für den Fotoabgleich beginne mit dem [Modellplan](lokalstudio/references/modellplanung.md).
