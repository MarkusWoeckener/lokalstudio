# Bildkritik mit einer Referenz

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Form mit einer Foto- oder Rendermaske vergleichen

Die [Kameraansichten](filmwerkstatt.md#einzelbildvarianten-und-renderübergabe) liefern transparente PNGs. Für eine bereits ausgerichtete, gleich große Fotomaske mit weißem Motiv auf Schwarz:

```powershell
python "$skill/scripts/formstudie.py" konturvergleich fotomaske.png render.png --referenzmaske hell --ausgabe arbeit/kontur
```

Für zwei transparente Bilder genügt der Aufruf ohne Maskenoption. `konturen.json` nennt fehlende, zusätzliche und gemeinsame Motivpixel sowie die Überdeckung (Schnittfläche geteilt durch Vereinigungsfläche). Im Kontrollbild steht Rot für fehlende, Grün für zusätzliche und Weiß für gemeinsame Flächen. Der Schwellenwert beträgt 128 von 255. Perspektive, Maßstab und Lage der Fotovorlage müssen vor dem Vergleich passen. Unterschiede innerhalb der Silhouette, etwa eine fehlende Augeneinlage, erfordern eine eigene Detailansicht.

Mit `scripts/critique.py` lässt sich prüfen, **wo** ein Render von einer freigegebenen Ansicht abweicht und **welche Bildeigenschaft** sich geändert hat. Das Werkzeug arbeitet lokal mit Python 3 und Pillow. Es schreibt lesbaren Text und auf Wunsch alle regionalen Messwerte als JSON. Eine identische Ansicht, eine benannte Motivregion und eine unveränderte Kontrollregion machen die Ergebnisse nachvollziehbar.

## Erster Vergleich

Wähle zwei gleich große, deckende 8-Bit-Bilder mit derselben Kamera und Farbtransformation. Blender-PNGs mit vollständig deckendem Alpha funktionieren. Für transparente Bilder zuerst denselben Hintergrund verwenden. Eine höhere Farbtiefe oder einen anderen Farbraum vorab bewusst umwandeln. Bilder aus verschiedenen Kamerapositionen lassen sich vergleichen, aber die Messwerte enthalten dann auch die Bewegung.

```powershell
python "$skill/scripts/critique.py" arbeit/referenz.png arbeit/variante.png
```

Ohne weitere Angaben entsteht ein Raster aus neun Feldern. Der Bericht nennt zu jedem Befund die Position in Pixeln, den Referenzwert, den neuen Wert, die Differenz und die zugehörige Toleranz. Das Raster kann kleine Fehler verdünnen. Für die fachliche Abnahme eine eng um das jeweilige Merkmal gelegte Region benennen.

```powershell
python "$skill/scripts/critique.py" arbeit/referenz.png arbeit/variante.png --region Bogen:70,26,180,114 --region Kontrollfeld:0,0,30,25 --report arbeit/bildkritik.txt --json arbeit/bildkritik.json
```

Die Koordinaten bedeuten links, oben, Breite und Höhe in ganzen Pixeln ab links oben. Links plus Breite und oben plus Höhe ergeben die ausgeschlossenen rechten und unteren Kanten. Im Beispiel brauchen die Eingabebilder mindestens 250 × 140 Pixel. Die Ausgabeordner müssen existieren. Explizite Regionen ersetzen das Raster. Der Exitcode ist 0 innerhalb aller Toleranzen, 1 bei Messabweichungen und 2 bei Eingabefehlern. Ein dokumentierter Lichtwechsel kann also absichtlich Exitcode 1 ergeben. [Ausschnitt für Auftrag und Panel umrechnen](en/produktionsrunde.md)

Die Koordinaten beziehen sich auf die sichtbare EXIF-Ausrichtung. Der JSON-Bericht enthält die SHA-256-Prüfsummen der beiden geprüften Dateien. Bei einer Wiederholung lassen sich deren erwartete Werte mit `--referenz-sha256` und `--kandidat-sha256` festhalten. Ein ausgetauschtes Bild wird dann vor dem Vergleich erkannt.

## Was die Rollen prüfen

- **Gestaltung.** Das Werkzeug meldet Änderungen der mittleren Helligkeit und des Kontrasts innerhalb jeder Region. Für einen Eingang im Gegenlicht die Türöffnung und ihre Einfassung getrennt auswählen. Prüfen, ob der Übergang noch lesbar ist und ob eine Abweichung zum gestalterischen Auftrag gehört.
- **Realismus und Detail.** Die mittlere Helligkeitsdifferenz benachbarter Pixel misst die lokale Kantenstärke. Sinkt sie nur am Mauerwerk, an dem sich Texturdetails zeigen sollen, Fokus, Texturauflösung und Beleuchtung anhand derselben Stelle vergleichen. Auch Rauschen und zusätzliche Textur erhöhen den Wert. Ein hoher Wert belegt weder Schärfe des Motivs noch Materialtreue.
- **Technik.** Die mittlere absolute RGB-Differenz erkennt auch Farbänderungen bei ähnlicher Helligkeit. Stark zunehmende Anteile fast schwarzer oder fast weißer Pixel zeigen Regionen, in denen eine Prüfung auf abgeschnittene Tonwerte sinnvoll ist. Gleichförmig schwarze oder weiße Materialien können solche Werte absichtlich erzeugen.

Für die Beurteilung einen Befund als Satz mit Bildnummer, Region, Messwert, sichtbarem Merkmal und Entscheidung festhalten. Beispiel: „Bild 36, Bogenkrone. Die Kantenstärke sinkt von 3,0 auf 1,5. An der zweiten Fuge von links geht die Schattenkante verloren. Fokus mit derselben Kamera nachprüfen.“ Das sichtbare Merkmal ausdrücklich am Bild belegen. Der Zahlenbericht allein kann die Ursache nicht unterscheiden.

## Sichtprüfung ohne freigegebenes Vergleichsbild

1. **Auftrag festhalten.** Benenne vor dem Betrachten ein erkennbares Merkmal und seine Position, etwa „Die obere mittlere Probe soll längs gemasertes Holz zeigen“. Bei einer freien Gestaltung beschreibt die Bildabsicht das Ziel. Ohne fachliche Vorgabe bleibt die Materialzuordnung offen.
2. **Gestaltung prüfen.** Das ganze Bild in Ausgabegröße ansehen. Ist das Zielmotiv auffindbar? Trennt es sich vom Hintergrund? Eine Beobachtung mit genauer Bildstelle notieren.
3. **Material und Realismus prüfen.** Motiv in Originalauflösung ansehen. Maserung, Kanten, Reflexe und Kontakt zum Untergrund einzeln beschreiben. Dieselbe Ansicht unter einem zweiten Licht prüfen, falls Licht und Material als Ursache infrage kommen. Bei der Materialtafel wechselt die Mitte oben von braun gestreift zu türkis gewölkt. Die beiden Oberflächen sind unterscheidbar. Die Zusammensetzung einer Glasur, der Schichtaufbau oder die historische Materialidentität erfordern eine Materialdefinition oder einen unabhängigen Befund.
4. **Technik prüfen.** An einer hellen, dunklen und detailreichen Stelle auf verlorene Zeichnung, Rauschen oder Treppenkanten achten. Bei Bewegung zwei benachbarte Bilder auf Flimmern prüfen. Existiert später ein freigegebenes Bild, kann der regionale Zahlenbericht die Beobachtung quantifizieren.
5. **Entscheiden und abschließen.** Pro Befund Bildnummer, Position, sichtbares Merkmal und verletztes Kriterium nennen. **Blockierend** bedeutet, dass ein Pflichtmerkmal fehlt oder seine Prüfung unmöglich ist. **Korrektur** bezeichnet eine belegte Abweichung mit erkennbarer Abhilfe. **Hinweis** bezeichnet eine Geschmacksfrage oder offene Deutung. Zuerst den folgenschwersten belegten Befund bearbeiten und dieselbe Ansicht erneut prüfen. Die Runde endet, wenn die Pflichtmerkmale erfüllt und alle erforderlichen Korrekturen geprüft sind. Fehlende sachliche Belege gehen als offene Frage an die fachlich zuständige Person. Deren Freigabe mit Bildversion und Umfang dokumentieren.

## Toleranzen

Die Werkseinstellungen sind Startwerte für gleich gerahmte Ansichten. Für verbindliche Vergleiche zunächst mehrere akzeptierte Render unter den üblichen Bedingungen messen und die Toleranzen mit dem Abnahmekriterium im Projekt festhalten. Überschreitungen zählen pro Messgröße. Vier Meldungen können von einer einzigen Belichtungsänderung stammen.

- `--brightness 12` begrenzt die absolute Änderung des Helligkeitsmittels auf 12 Stufen der Skala 0 bis 255. `--contrast 8` begrenzt die absolute Änderung der Standardabweichung in denselben Stufen. Gemessen wird im ausgegebenen Bild, nicht in physikalischen Belichtungswerten.
- `--edge-percent 35 --edge-floor 0.8` meldet eine Änderung der Kantenstärke, wenn sie **beide** Grenzen überschreitet. Die Mindestschwelle verhindert große Prozentmeldungen bei nahezu glatten Referenzflächen.
- `--difference 12` erlaubt eine mittlere absolute RGB-Abweichung von 12 Stufen pro Kanal und Pixel.
- `--clipping 3` erlaubt jeweils drei Prozentpunkte Zunahme in den Helligkeitsbereichen 0–4 und 251–255. Diese Grenzen liegen am Rand des darstellbaren Bereichs. Einzelne übersteuerte Farbkanäle können der Helligkeitsprüfung entgehen.

Der JSON-Bericht enthält auch die Werte aus unauffälligen Regionen. Die Bereiche `box_xyxy` enden rechts und unten exklusiv. Pillow berechnet die angegebenen Pixelstatistiken und Kanalunterschiede. [Pillow ImageStat](https://pillow.readthedocs.io/en/stable/reference/ImageStat.html) · [Pillow ImageChops](https://pillow.readthedocs.io/en/stable/reference/ImageChops.html)

## Gemessene Kontrollen

Ein mit Blender 5.3.0 gerendertes Bild des mitgelieferten Steinbogens bei 320 × 180 Pixeln diente als Ausgangspunkt. Die Eingriffe wurden anschließend im Bild vorgenommen, damit ihre Position und Art bekannt waren. Geprüft wurden das Bogenfeld und eine unveränderte Ecke.

- Die identische Kopie blieb in allen neun Rasterfeldern innerhalb der Toleranzen.
- Ein Gauß-Weichzeichner mit Radius 4 im Bogenfeld senkte dort die Kantenstärke von 3,03 auf 1,54. Nur diese Messung überschritt die Toleranz.
- Eine lokale Abdunklung auf 50 Prozent senkte die mittlere Helligkeit von 131,68 auf 65,55. Das Kontrollfeld blieb unauffällig.
- Ein weiß gefülltes Bogenfeld löste fünf Messabweichungen aus, darunter den Anstieg fast weißer Pixel. Die Kontrollregion blieb unauffällig.

Diese Kontrollen prüfen Messung, Zuordnung und Exitcodes. Eine andere Bildauflösung, eine bewegte Kamera oder eine fachliche Aussage zur Geometrie erfordern jeweils eine eigene Referenz.
