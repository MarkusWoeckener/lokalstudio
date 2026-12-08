# Atmosphäre und Umgebungsbau in Blender

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

Das lokale Beispiel erzeugt eine editierbare Küste mit vier Felsen, Wasser, Tageshimmel, einer rot-hellen Messlatte und animiertem Bodennebel. Die sichtbare Bewegung kommt aus den Nebelbänken. Das Beispiel benötigt Blender und verwendet ausschließlich prozedurale Geometrie und Shader.

## Küste als eigene Szene erzeugen

Blender arbeitet im Hintergrund. Die Ausgabe muss ein neuer Dateiname sein.

```powershell
$blender = $env:LOKALSTUDIO_BLENDER
if (-not $blender) { $blender = "blender" }
& $blender -b --factory-startup --disable-autoexec --threads 4 --python-exit-code 1 --python "$skill/scripts/landschaft.py" -- --demo --output arbeit/kueste.blend
python "$skill/scripts/studio.py" render arbeit/kueste.blend arbeit/kueste-start --start 1 --end 1 --scale 50 --samples 8
python "$skill/scripts/studio.py" render arbeit/kueste.blend arbeit/kueste-ende --start 96 --end 96 --scale 50 --samples 8
```

Die Übung umfasst 96 Bilder bei 24 Bildern/s. Die Kamera bleibt stehen, sodass sich Änderungen zwischen Anfang und Ende den Nebelbänken zuordnen lassen. Für eine farblich identische Vergleichsszene ohne sichtbaren Nebel den Erzeugungsbefehl mit einem neuen Zielnamen und `--density 0` wiederholen. Bei einem Rendervergleich dieselbe Bildnummer, Auflösung und Abtastung verwenden.

## Einzelne Teile in ein eigenes Projekt übernehmen

```powershell
& $blender -b --factory-startup --disable-autoexec --threads 4 arbeit/eigene.blend --python-exit-code 1 --python "$skill/scripts/landschaft.py" -- --parts nebel,massstab --density 0.09 --output arbeit/eigene-mit-nebel.blend
```

Die neue Datei enthält eine eigene Sammlung **Lokalstudio · Küste**. Die verfügbaren Teile heißen `nebel`, `fels`, `wasser`, `himmel` und `massstab`. Explizit nur die benötigten Teile nennen. `himmel` setzt eine neue Welt für die aktive Szene. `--camera` aktiviert zusätzlich die mitgelieferte Küstenkamera. Ohne diese Option verwendet eine vorhandene Szene weiter ihre bisherige Kamera. Eigene Projekte mit externen Bibliotheken oder Texturen über ihre üblichen Blender-Projektpfade laden.

Alle Längen im Skript sind Blender-Einheiten. Die Demo setzt metrische Einheiten mit Faktor 1. Die vier abwechselnd gefärbten Abschnitte der Messlatte sind je 0,25 Einheiten hoch. Für Projekte mit abweichender Skalierung den Umrechnungsfaktor berücksichtigen. Das Wasser liegt um die Höhe Z = 0. Die Elemente können nach Übernahme passend zum Projekt versetzt werden.

## Bodennebel und bewegte Bänke

Das Volumen liegt in einem begrenzten Quader von 30 × 28 × 3,2 Einheiten. Seine lokale relative Höhe `h` reicht vom Boden bei 0 bis zur Oberkante bei 1. Der Shader multipliziert die gewählte Maximaldichte mit `(1 − h)²` und mit einem räumlichen Rauschmuster. Bei gleicher Musterstärke bleibt auf halber Höhe ein Viertel der Bodendichte, an der Oberkante null. So bleiben Gipfel und höhere Bauwerke erkennbar, während sich die bodennahen Konturen verändern.

`--density` bestimmt die maximale Dichte, standardmäßig 0,18. `--drift` verschiebt das Rauschmuster zwischen Bild 1 und 96 entlang seiner X-Koordinate, standardmäßig um 1,6 Textureinheiten. Bei einem negativen Wert kehrt sich die Bewegungsrichtung um. Für stehenden Nebel `--drift 0` verwenden. Die Größe und Lage des Nebelquaders lassen sich am Objekt ändern. Die Knoten im Material **Küste · Höhennebel** bleiben editierbar.

## Wasser, Fels und Himmel

Die Wassergeometrie überlagert zwei Wellenrichtungen und läuft am äußeren Rand glatt zum Horizont aus. Eine zweite, feinere Normalenstruktur bricht die Spiegelung. Das Beispiel verwendet eine ruhende Wasseroberfläche. Die Felsgruppe verformt vier unterschiedliche polygonale Körper mit räumlichem Rauschen. Eine Farbrampe und feines Relief variieren die Gesteinsoberfläche. Diese Formen sind frei entworfen.

Der Weltshader nutzt Blenders Tageshimmel und beleuchtet die Szene aus der Umgebung. Sonnenhöhe und -richtung lassen sich am Sky-Texture-Knoten ändern. Den Effekt bei fester Kamera und unveränderter Belichtung am Schattenwurf der Felsen und an der Spiegelung prüfen. [Blender-Handbuch zur Weltbeleuchtung](https://docs.blender.org/manual/en/latest/render/lights/world.html)

## Geprüftes Beispiel

Blender 5.3.0 renderte die Szene ohne Oberfläche mit Cycles, acht Samples, 320 × 180 Pixeln und festem Zufallsstartwert. Bild 1 und Bild 96 unterschieden sich im Mittel um 2,15 RGB-Stufen je Kanal auf der Skala 0–255. Bei unveränderter Kamera am ersten Bild ergaben Nebel und klare Luft einen Unterschied von 8,58 Stufen. Das gespeicherte Modell enthielt vier Felsen, 12.661 Wasser-Meshpunkte und eine Messlatte mit der Gesamthöhe 1,00. Ein separater Test übernahm ausschließlich die Messlatte in den Steinbogen. Nach erneutem Öffnen enthielt die Kopie die vier neuen Abschnitte sowie die bestehende Kamera, Welt und alle 13 Keilsteine.
