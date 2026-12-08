# Bild, Raum und Modell

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Bildgestaltung

Entscheide vor der ersten Einstellung, welches Detail man erkennen soll und welche sichtbare Referenz den Maßstab vermittelt. Für die Wölbung eines Bogens zeigt eine frontale orthografische Ansicht die Kontur; eine seitlich versetzte Perspektivkamera macht zusätzlich die Tiefe der Steine lesbar. Ein identischer Kamerastandpunkt erlaubt den späteren Abgleich einer Variante. Referenz, Kameraposition, Brennweite und fachlich ungesicherte Details getrennt festhalten.

### Drei Ausgangspunkte für den Look

- **Materialtafel.** Orthografische Kamera, identische Probengeometrie, neutrales `weich`-Setup. Die Probengröße im Bild konstant halten. Diese Einstellung eignet sich für Vergleiche von Maserung, Körnung, Farbe und Reflexen.
- **Architektur im Streiflicht.** Perspektivkamera am dokumentierten Aufnahmestandort und `streiflicht` auf die Fassade. Im Beispiel mit 36-mm-Sensor zunächst 35 und 55 mm vom selben Standpunkt vergleichen. Danach die Referenz für den Bildausschnitt wählen und die Schattenseite der Fuge auf Lesbarkeit prüfen. Ein Standortwechsel verändert auch die Perspektive.
- **Transparente Nahaufnahme.** Eine helle und eine dunkle Form hinter dem Objekt anordnen und `gegenlicht` verwenden. Die Formen machen Brechung und Kante unterscheidbar. Bei einer Perspektivkamera im Blender-Kameradatenblock `Depth of Field` aktivieren und auf die vordere Oberfläche fokussieren. Als Startvergleich bei identischer Optik f/2,8 und f/8 rendern. Die kleinere Öffnung (f/8) erweitert den Schärfebereich. Am endgültigen Ausgabeformat kontrollieren, ob das zu beurteilende Detail vollständig erkennbar bleibt.

Mit dem [Materialstudio](materialstudio.md) lassen sich die Lichtaufbauten auf eigene benannte Objekte anwenden. Die [Filmwerkstatt](filmwerkstatt.md) vergleicht die Brennweiten an einer Perspektivkamera und erstellt die Einstellungsliste.

## Materialien und Licht

Im Beispiel definiert `surface()` die Materialien und `area()` zwei voneinander unabhängige Leuchten. Die Rauheit beeinflusst die Breite der Reflexion. Das Noise-Signal steuert ausschließlich die kleinen Oberflächennormalen. Ein Materialtest kann daher die Rauheit ändern, während Grundfarbe, Bump, Kamera und Licht gleich bleiben. Bei historischen Materialien eine belegte Oberflächenart über ein geeignetes Referenzfoto prüfen.

```powershell
python "$skill/scripts/studio.py" example arbeit/matt.blend --roughness 0.85
python "$skill/scripts/studio.py" example arbeit/glatt.blend --roughness 0.18
python "$skill/scripts/studio.py" render arbeit/matt.blend arbeit/mattbild --start 36 --end 36
python "$skill/scripts/studio.py" render arbeit/glatt.blend arbeit/glattbild --start 36 --end 36
python "$skill/scripts/studio.py" compare arbeit/mattbild/frame-000036.png arbeit/glattbild/frame-000036.png arbeit/vergleich
```

Für einen Beleuchtungstest stattdessen die Rotation, Fläche oder Leistung genau einer Leuchte variieren. Die gleiche View-Transform verwenden. Bei Streiflicht die Schatten vor allem an der vom Licht abgewandten Fugenkante prüfen.

## Bildkritik

`compare` erzeugt eine Gegenüberstellung und einen lesbaren JSON-Bericht. Er nennt die mittlere absolute Kanalabweichung auf der Skala 0–255, mittlere Helligkeit sowie sehr dunkle und sehr helle Bildanteile. Ein identischer Kamerastand ist für Materialvergleiche wichtig. Bei Animationsbildern belegt eine Abweichung lediglich, dass sich Bildinhalte geändert haben. Prüfe separat Silhouette, Anschluss an Nachbarobjekte, Größenverhältnis und fachliche Übereinstimmung mit der Referenz. Pro Befund Bildnummer, konkrete Stelle und erforderliche Korrektur angeben.

## Atmosphäre

Die Option `--mist 0.008` erzeugt einen begrenzten Körper mit Volumenstreuung. Mit `--mist 0` entsteht dieselbe Szene bei klarer Luft. Volumen im tatsächlich sichtbaren Raum begrenzen. Die Wirkung an Konturen in Vorder- und Hintergrund beurteilen. Wenn beide gleich stark verblassen, Position und Ausdehnung des Volumens prüfen. Bei körnigen Lichtkegeln einen kleinen Bildausschnitt mit höheren Cycles-Samples vergleichen.

## Umgebungsbau

Modelliere zunächst begehbare Ebene, Baukörper und Horizont in den vorgesehenen Einheiten. Verwende bei Rekonstruktionen den zugrunde liegenden Grundriss als Referenz. Aus der späteren Kameraposition prüfen, ob Hintergrundformen die Silhouette des Motivs schneiden oder Maßstab vortäuschen. Wiederkehrende Bauteile können echte Instanzen desselben Meshs sein. Für Wetter- oder Tageszeitvarianten die Beleuchtung getrennt von der Geometrie führen.

## Modellierung

`scripts/build_arch.py` enthält eine parametrisierte Keilsteinform. Die Kontur entsteht aus Innenradius, Außenradius und Winkelintervall. Beim Bauen eines eigenen Objekts die verwendeten Maße und Bezugspunkte am Modell festhalten. Kleine Fasen erst anbringen, wenn Silhouette und Anschlussflächen stimmen.

```powershell
python "$skill/scripts/studio.py" asset arbeit/bogen.blend arbeit/modellpruefung --prefix Keil --prefix Pfeiler --views --glb
```

Der Befehl verarbeitet die zum Präfix passenden Meshobjekte der aktuellen Szene am gespeicherten Bild. Ohne Präfix erfasst er alle Meshobjekte. `modell.json` enthält Weltkoordinaten-Grenzen nach Anwendung der Modifikatoren, Dreieckszahl, UV-Ebenen, Materialien, offene Kanten und flächenlose Polygone. Die Abmessungen sind in Blender-Einheiten angegeben; `scale_length` dokumentiert den eingestellten Maßstabsfaktor. Bei massiven Bauteilen sind offene Kanten ein Anlass zur Prüfung; bekanntermaßen offene Flächen können beabsichtigt sein.

`--views` schreibt vier orthografische Prüfaufnahmen mit neutraler Beleuchtung. `--glb` schreibt die ausgewählten Meshobjekte als `modell.glb`. Der Helfer ist für statische Meshes ausgelegt. Prozedurales Blender-Shading vor einem Engine-Export auf exportierbare Materialkanäle und bei Bedarf Texturen abbilden. Für die Abnahme das importierte Modell in der Ziel-Engine auf Maßstab, Orientierung und sichtbare Materialabweichungen prüfen.
