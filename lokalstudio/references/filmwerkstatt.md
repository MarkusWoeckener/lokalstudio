# Filmwerkstatt

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

Blender und FFmpeg verwenden dieselben Programmpfade wie `studio.py`. Für die Bewegungsmessung nutzt das System-Python zusätzlich NumPy. Jeder Aufruf schreibt in ein neues Ausgabeverzeichnis.

## Produktionsplanung und Bildgestaltung

```powershell
python "$skill/scripts/produktion.py" plan --titel "Baudetail im Streiflicht" --ausgabe arbeit/dreh
python "$skill/scripts/produktion.py" schnittplan arbeit/dreh/filmplan.json --ausgabe arbeit/zeit
```

Bearbeite `filmplan.json` zwischen den Aufrufen. Halte dort Ziel, Lichtstimmung, Herkunft der Bildreferenz und die am Bild zu beantwortende Frage fest. Pro Einstellung genügen Motiv, benannte Kamera, Brennweite, wirksame horizontale Sensorbreite, Bewegung und Anschluss an den nächsten Schnitt. Eine Totale zeigt Lage und Größenverhältnis, eine Detailaufnahme kann am selben Objekt eine Fuge oder Gravur lesbar machen. Für einen belegbaren Materialvergleich Bildausschnitt und Licht gleich lassen. Ist die Quelle eine Rekonstruktion, den gesicherten Befund beim Referenzeintrag vermerken.

Die Quellbildnummern `start` und `end` sind eingeschlossen. `zeitplan.json` enthält Startzeit und Dauer jeder Einstellung auf der gemeinsamen Zeitachse sowie den horizontalen Bildwinkel eines geradlinig abbildenden Objektivs. Das setzt die zur Ausgabe passende horizontale Sensorbreite voraus. Der Bildwinkel im Plan ändert die gespeicherte Blender-Kamera nicht. `schnitt.json` kann direkt an `python "$skill/scripts/studio.py" cut arbeit/zeit/schnitt.json arbeit/film.mp4` gehen, sobald die Bildfolgen am im Plan angegebenen Ort vorliegen. Pfade im Filmplan sind relativ zu dessen Datei.

Optionales `grade` einer Einstellung und die Audio-Cues werden in den Schnittplan übernommen. Eine lokale `grade.lut` bezieht sich ebenso wie eine Audiodatei auf den Ordner des Filmplans.

### Eigenes Briefing bis zur Blender-Szene

Ein eigener Auftrag nimmt Titel, Bildziel, Bildrate und die Dauer jeder Einstellung in Sekunden auf. Für jede Einstellung eine vorhandene Perspektivkamera der Szene und die gewünschte Brennweite benennen. Das Beispiel ist ein viersekündiger Film.

~~~json
{"titel":"Detail am Sockel","fps":24,"dauer_s":4,"gestaltung":{"ziel":"Lage und Absatz zeigen"},
 "einstellungen":[
   {"id":"uebersicht","motiv":"Ganzer Sockel","kamera":"Filmkamera","dauer_s":2.5,"brennweite_mm":32},
   {"id":"detail","motiv":"Absatz","kamera":"Filmkamera","dauer_s":1.5,"brennweite_mm":65}]}
~~~

~~~powershell
python "$skill/scripts/produktion.py" plan --briefing arbeit/briefing.json --ausgabe arbeit/auftrag
python "$skill/scripts/atelier.py" drehplan arbeit/dreh --szene arbeit/sockel.blend --shots arbeit/auftrag/filmplan.json --vorschau
python "$skill/scripts/studio.py" render arbeit/dreh/einstellung-001.blend arbeit/dreh/bilder-001
python "$skill/scripts/studio.py" render arbeit/dreh/einstellung-002.blend arbeit/dreh/bilder-002
python "$skill/scripts/studio.py" cut arbeit/dreh/schnitt.json arbeit/sockel.mp4
~~~

Die Zeitplanung rundet aufgelaufene Schnittzeiten gemeinsam auf ganze Frames. Eine angegebene Gesamtdauer muss dieselbe Bildzahl ergeben. Mit `quellstart` lässt sich pro Einstellung eine konkrete Stelle der Originalanimation wählen, auch mehrfach oder in anderer Reihenfolge. Standard sind fortlaufende Quellbilder ab 1 und 36 mm horizontale Sensorbreite. Die Bildabsicht, der Referenzhinweis, Bewegung und Anschluss bleiben im bearbeitbaren Filmplan. Kamerabewegungen kommen in diesem Ablauf aus der ausgewählten Szenenkamera. Für neue Bewegungen den [Kameraschlüssel- und Referenzregieweg](en/regie-werkzeuge.md) verwenden.

Der Drehplan erzeugt eine bearbeitbare Szenenkopie je Einstellung mit den zugehörigen Bildgrenzen, der geplanten Bildrate und Optik. `--vorschau` rendert das erste Bild jeder Einstellung. Die Bildnummern aus `drehplan.json` beziehen sich auf die ursprüngliche Szene, die Filmzeiten in `zeitplan.json` auf den fertigen Schnitt. Bestehende Filmpläne mit `start` und `end` lassen sich direkt an `drehplan` übergeben.

## Kamera am Foto ausrichten

```powershell
python "$skill/scripts/fotokamera.py" figur.blend museumsfoto.jpg passpunkte.json --ausgabe arbeit/fotokamera
```

In `passpunkte.json` steht eine Liste unter `points`. Jeder Eintrag benötigt `name`, die Blender-Weltkoordinate `xyz`, die Pixelkoordinate `px` des gleichen Merkmals im aufrecht angezeigten Foto und `role` mit `fit` oder `check`. Ein Eintrag sieht beispielsweise so aus: `{"name":"Ohrspitze links","xyz":[0.08,-0.07,1.21],"px":[143,15],"role":"fit"}`. Als Pixelursprung gilt die Mitte des linken oberen Pixels. Modellpunkte lassen sich in Blender an benannten Merkmalen oder über einen Oberflächentreffer einer bekannten Modellansicht ablesen. Auf dem Foto die Punkte manuell zuordnen. Eine vollständige Eingabedatei liegt im übergebenen Anubis-Test bei.

Für räumliche Motive mindestens sechs unterschiedliche Passpunkte mit Tiefenstaffelung markieren. Ebene Vorlagen mit bekannter Brennweite erlauben vier über die Fläche verteilte Passpunkte. Die [Modellplanung](en/modellplanung.md) beschreibt die Prüfung mit einer maximalen Abweichung je Kontrollmarke und den anschließenden Vergleich mit der sichtbaren Modellkontur. Zusätzliche, vorher bestimmte Kontrollpunkte bleiben bei der Schätzung außen vor. Eine zentrale Perspektivkamera mit quadratischen Pixeln schätzt Position, Orientierung und Brennweite. Eine bekannte effektive Brennweite bezogen auf die aktuelle Bildauflösung lässt sich mit `--brennweite-px` festhalten. Objektivverzeichnung, verschobener Hauptpunkt und Modellfehler beeinflussen das Ergebnis. Ein Wert an der Brennweitensuchgrenze oder große Kontrollfehler verdienen eine Untersuchung anhand weiterer Ansichten.

Die Ausgabe enthält eine Szenenkopie mit aktiver Fotokamera, ein Rendering, die Eingabepunkte und `kamera.json`. Der Bericht enthält die gemessene und projizierte Position jedes Merkmals, den Abstand in Pixeln sowie getrennt RMS, Median und Maximum für beide Punktgruppen. Blender prüft die Projektion seiner tatsächlichen Kamera erneut. Bewegte Szenen zuvor am gewünschten Bild speichern. Die Kopie verwendet die Abmessungen des Fotos und rendert direkt aus der Kamera.

## Renderzeiten je Einstellung

```powershell
python "$skill/scripts/produktion.py" renderzeiten szene.blend --bild 1 --skala 35 --wiederholungen 3 --ausgabe arbeit/renderzeiten
```

Der Hintergrundprozess wärmt die Szene einmal auf. Für jede unterstützte aktive Einstellung rendert er dann Paare aus Ausgangswert und genau einer Änderung. Die Reihenfolge wechselt. Cycles untersucht Samplezahl, Entrauschung, indirekte Lichtpfade und gegebenenfalls Bewegungsunschärfe. EEVEE prüft die in der lokalen Blender-Version verfügbaren Eigenschaften für Samples, Raytracing, Schatten und Bewegungsunschärfe. Inaktive oder nicht verfügbare Varianten stehen separat im Bericht. Die Vergleichsbilder und Zeitangaben betreffen die angegebene Auflösung, Kamera und Bildnummer.

`messung.txt` sortiert nach dem Median der Zeitdifferenzen. `bericht.json` enthält die Einzelmessungen einschließlich PNG-Schreiben, Reihenfolge und mittlere Bilddifferenz. Der Bildvergleich hilft, den Preis eines Zeitgewinns abzuschätzen. Bei schwankender Richtung die Zahl der Wiederholungen erhöhen. Das Ausgangsprojekt übernimmt keine der Diagnoseeinstellungen.

## Einzelbildvarianten und Renderübergabe

Für einen Form- oder Materialvergleich rendert `studio.py views` das gespeicherte Einzelbild aus mehreren vorhandenen Kameras. Ein Beispiel mit den Namen aus dem Anubis-Modell:

```powershell
python "$skill/scripts/studio.py" views Anubis.blend arbeit/figuransichten --camera "Front | Ohren und Brust" --camera "Kopf | Nordprofil" --collection "Anubis | Figur" --scale 50
```

Ohne `--collection` erscheint die gesamte Szene. Der Filter übernimmt die Objekte der Sammlung einschließlich Untersammlungen. Vorhandene Lampen und Weltbeleuchtung wirken weiter. Ausgeblendete Geometrie verliert auch ihre Schatten und Reflexionen. Ausgabe sind transparente PNGs, Kameranamen und Bildnummer in `ansichten.json` sowie eine offline lesbare `index.html` mit vergrößerbaren Einzelbildern. Sequenzeditor und Compositor sind für diese direkten Kameraansichten deaktiviert. Der Befehl benötigt einen neuen Ausgabeordner.

```powershell
python "$skill/scripts/produktion.py" varianten arbeit/bogen.blend --bild 24 --feld brennweite --werte 35 55 --skala 50 --ausgabe arbeit/objektivtest
python "$skill/scripts/produktion.py" packen arbeit/bogen.blend --ausgabe arbeit/renderpaket
```

Für zwei Bildausschnitte variiert `brennweite` die aktive Perspektivkamera bei identischem Standort. `belichtung` variiert die Belichtung in Blendenstufen, `samples` die Abtastung in Cycles. Das Berichtsfeld `sekunden` misst Rendern und Schreiben je Einzelbild in derselben Blender-Sitzung. Der erste Lauf kann etwa durch Shader-Aufbau länger dauern. Für eine Zeitentscheidung denselben Versuch mit umgekehrter Reihenfolge wiederholen. Die PNGs lassen sich über `studio.py compare` direkt vergleichen.

`packen` bettet packbare Ressourcen in eine neue `szene.blend` ein, öffnet sie wieder und prüft Blenders Liste externer Dateipfade. Verknüpfte Blend-Bibliotheken oder zurückbleibende externe Dateien führen zum Abbruch. Bei Videostrips, Simulationen oder Add-on-Abhängigkeiten die gesonderte Übergabe am Zielrechner prüfen. Die Blender-Version und der Bildbereich stehen im Bericht. Das übergebene Einzelbild oder die Sequenz wird mit `studio.py render` erzeugt.

## Schnitt und Bewegung aus einem Referenzfilm

```powershell
python "$skill/scripts/produktion.py" referenz arbeit/referenz.mp4 --schwelle 10 --ausgabe arbeit/referenzmessung
```

`referenz.json` nennt zu jedem Bild die Präsentationszeit, die Helligkeitsänderung und den FFmpeg-Schnittwert. `schnittkandidaten` markiert starke Bildwechsel. Bei zu vielen Treffern die Schwelle erhöhen. Die Verschiebung wird über Phasenkorrelation auf einem Raster von 160 × 90 Pixeln geschätzt. Ein positives `dx` bedeutet Bildbewegung nach rechts, positives `dy` nach unten. Am Schnitt sowie bei schwachem Signal bleibt das Feld leer. Ein Lichtblitz kann einen Schnitt vortäuschen. Ein bewegter Vordergrund kann die Messung dominieren. Ob sich die Kamera oder das Motiv bewegt, entscheidet der Vergleich der betroffenen Bilder.

## Lokal mastern und Tonquellen dokumentieren

```powershell
python "$skill/scripts/produktion.py" master arbeit/mischung.wav --quellen arbeit/dreh/audioquellen.csv --lufs -23 --true-peak -1 --ausgabe arbeit/master
```

Trage in der CSV pro Quelle Datei, Herkunft, Urheber, Lizenz oder eigene Aufnahme, Nachweis und Bearbeitung ein. Bei unbekannter Herkunft die Unsicherheit benennen. Das Protokoll dokumentiert die Angaben und ersetzt keine Rechteklärung. Bei einer fertigen Mischung gehören alle verwendeten Quellen hinein.

Der erste FFmpeg-Durchlauf misst die integrierte Lautheit und den True Peak. Der zweite nutzt diese Messung und schreibt `master.wav` als 24-Bit-PCM mit 48 kHz. Anschließend misst das Werkzeug das Ergebnis erneut. `mastering.json` enthält Istwerte, gewählte Ziele und das tatsächlich verwendete lineare oder dynamische Verfahren. Die Ziele an die geplante Ausspielung anpassen. Eine beherrschte Spitzenlautstärke belegt noch keine verständliche Sprache.

## Lokal geprüfte Beispiele

Mit dem Steinbogen ergaben zwei Einstellungen 72 Bilder bei 24 fps und drei Sekunden Laufzeit. Der 35-/55-mm-Vergleich lieferte zwei unterschiedliche Cycles-Renderings bei gleichem Standort. Ein Testpaket mit externer PNG-Textur enthielt die Textur eingebettet, meldete nach dem Öffnen keine externen Pfade und ließ sich rendern. In einem 24-Bilder-Testfilm erkannte die Analyse den einzigen Schnitt bei 1,000 s und die vorgegebenen horizontalen Verschiebungen von +1 und −2 Rasterpixeln pro Bild. Der fünfsekündige Testton wurde von −35,75 auf gemessene −22,95 LUFS bei einem Ziel von −23 LUFS gebracht. Das Beispiel misst technische Funktion, ein Abhören einer realen Mischung bleibt eine eigene Prüfung.

Die Verfahren nutzen freie Programme und lokal verfügbare Dateien. [FFmpeg-Filter für Schnittanalyse und Lautheit](https://ffmpeg.org/ffmpeg-filters.html) · [Blender-Dokumentation zu gepackten Ressourcen](https://docs.blender.org/manual/en/latest/files/blend/packed_data.html)
