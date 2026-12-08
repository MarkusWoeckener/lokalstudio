# Look wählen, Motivoptik planen und Bildwirkung prüfen

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Vor der Shotliste

Die sechs editierbaren Karten beschreiben Lichtfarben, Lichtposition, Belichtung, Brennweite und drei Kameradistanzen. Sie sind lokale Entwürfe zu Großstruktur, Abendzimmer, Meer bei Nacht, Morgenfenster, Grasland und Waldweg. Das Feld `basis` benennt eine passende Atelierkulisse. Die Anwendung auf ein vorhandenes Modell erzeugt eine Kopie mit eigener Kamera und zwei Flächenleuchten. Bereits vorhandene Szenenleuchten werden in der Kopie fürs Rendering ausgeblendet. Die Materialien bleiben für den Vergleich erhalten. Mit derselben Losnummer und derselben Kartenliste ist die Auswahl wiederholbar. Kopiere die mitgelieferte Datei zum Bearbeiten in dein Projekt und wähle sie mit `--karten arbeit/lookkarten.json` aus. [Vorlage für Lookkarten](../templates/atelier/lookkarten.json)

~~~powershell
python "$skill/scripts/bildentwurf.py" lookwahl arbeit/vorschlag --los 17 --ohne waldweg
python "$skill/scripts/bildentwurf.py" lookwahl arbeit/abend --auswahl abendzimmer --szene stuhl.blend --motiv Stuhl
~~~

Ohne Szene liefert der Befehl die gewählte Karte. Mit Szene erzeugt er die Blender-Datei, eine gerenderte Vorschau und die Auswahl im JSON-Bericht. `--auswahl` und `--ohne` können mehrere Karten begrenzen. `--karten` nimmt einen eigenen Katalog im selben Format an. Einen ausgewählten Look als Shotziel im Briefing festhalten. Lichtleistung und Kameraabstände skalieren mit dem Motiv. Zusätzliche Gebäude, Vegetation oder ein Meer kommen aus der gewählten Kulisse.

## Bildausschnitt und Schärfentiefe

~~~powershell
python "$skill/scripts/bildentwurf.py" optik arbeit/optik --szene modell.blend --motiv Sitz --motiv Lehne --bildbreite 0.65 --unschaerfe-px 1
~~~

Die aktuelle Perspektivkamera liefert Standort und Blickrichtung. `--kamera` und `--frame` wählen andere Eingaben. Aus den ausgewerteten Meshvertices berechnet das Werkzeug für die Momentaufnahme die Brennweite für den gewünschten horizontalen Bildanteil, die nahe und ferne Motivebene sowie Fokus und Blende. Eine räumlich ausgedehnte Gruppe kann aus mehreren benannten Meshes bestehen. Die Brennweite gilt für den horizontalen Sensor der Entwurfskamera. Ein Objekt hinter der Kamera oder ein angeschnittenes Motiv führt zu einer Fehlermeldung. Den Standort für eine andere Perspektive zuerst in der Szene wählen.

Das Unschärfebudget bezeichnet den geometrischen Durchmesser des Zerstreuungskreises bei der aktuellen Renderbreite, ohne Bewegungs- oder Pixelrekonstruktionsfilter. Der Fokus liegt im harmonischen Mittel der axialen Tiefen. Dadurch erhalten ihre Endpunkte im perspektivischen Cycles-Kameramodell denselben Unschärfedurchmesser. Für three.js gibt der Bericht den Blendenradius in Millimetern aus. Beim bestehenden Webrenderer erwartet `--aperture` Meter, alternativ `--focal` und `--fstop` direkt verwenden. [Cycles-Strahlengang](https://github.com/blender/blender/blob/main/intern/cycles/kernel/camera/camera.h) · [Umrechnung der Blende in Cycles](https://github.com/blender/blender/blob/main/intern/cycles/blender/camera.cpp)

## Enthüllung durch ein Vordergrundobjekt

~~~powershell
python "$skill/scripts/bildentwurf.py" enthuellung arbeit/aufdeckung --szene film.blend --motiv Figur --frames 1 12 24 --min-zuwachs 0.65
~~~

Pro gewähltem Frame vergleicht das Werkzeug eine sichtbare Objektmaske mit einer freigestellten Maske aus derselben Kamera. Ein Anstieg von 0,20 auf 0,85 entspricht 0,65. Die Regel bewertet die Änderung zwischen erstem und letztem Frame und weist alle Zwischenwerte aus. Wenn die freigestellte Maske in einem Prüfbild leer ist, bleibt das Ergebnis unbelegt. Der Test prüft die deckende Geometrie innerhalb des aktuellen Bildausschnitts. Er beurteilt weder Lesbarkeit noch Lichtdurchlässigkeit. Regel verfehlt oder unbelegt ergibt Exitcode 2.

## Referenzähnliche Filmpassagen finden

~~~powershell
python "$skill/scripts/referenzabstand.py" vorlage.mp4 entwurf.mp4 arbeit/passagen.json --takt 4 --min-sekunden 1 --max-rms 0.06
~~~

Die Prüfung meldet zeitlich zusammenhängende Paare eigener und fremder Bildpassagen. Die Zeitmarken beginnen jeweils bei 0. Der Vergleich nutzt normalisierte RGB-Bilder mit 24 × 16 Pixeln und fester Abtastrate. Er findet auch zeitversetzte Ausschnitte oder leichte Änderungen durch die Kodierung. Ein Treffer oder zu wenig auswertbares Material ergibt Exitcode 2. Ein Prüfauftrag mit ausdrücklich gewünschter Referenztreue kann solche Treffer gezielt auswerten. Für eigenständige Gestaltung die passende Passage sichten. Das Ergebnis erlaubt keine Aussage über Urheberschaft und erkennt konzeptionelle Übernahmen, Ausschnittänderungen oder neue Perspektiven nur eingeschränkt.
