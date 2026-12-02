# Lokalstudio

[English](SKILL.md)

Lies diese Datei über die Skill-Erkennung deines Agenten oder direkt über ihren Pfad. Für die Ausführung sind Zugriff auf die lokale Konsole und die Werkzeuge des jeweiligen Arbeitsbereichs erforderlich.

Alle Befehle in den Referenzen sind relativ zu diesem Skill-Ordner. Die Werkzeuge funktionieren auch direkt in der Konsole. Lege die Arbeits- und Ausgabedateien im jeweiligen Projekt ab. Die Beispiele sind frei konstruierte Übungsszenen. Für historische Rekonstruktionen kommen Maße, Materialzuordnung und Bauzustand aus den Quellen des Projekts.

## Arbeitsbereich wählen

Automatische Modellierung und Exporte in einem eigenen Blender-Hintergrundprozess ausführen. Die gewünschte Projekteingabe und einen neuen Ausgabepfad ausdrücklich angeben. Die Lokalstudio-Befehle für Blender verwenden diesen Ablauf.

Bei einer ausdrücklich beauftragten Live-Bearbeitung vor dem ersten Schreibzugriff die verbundene Sitzung prüfen. `bpy.data.filepath` auslesen, den aufgelösten Pfad mit der gewünschten Projektdatei vergleichen und `bpy.data.is_dirty` abfragen. Ein leerer Pfad bezeichnet eine ungespeicherte Datei. Bei abweichender Datei die gewünschte Eingabe in einem eigenen Prozess öffnen. Würden beim Öffnen, Zurücksetzen oder Ersetzen der Szene Änderungen verloren gehen, einen eigenen Prozess verwenden oder klären, wie die Live-Änderungen erhalten werden sollen.

Die Nummern entsprechen den 13 angeforderten Bereichen und dienen zur Zuordnung.

Für Modelle nach Zeichnungen, Character-Sheets oder markierten Screenshots zuerst die [Mehransichtsvorlagen im Modellplan ausrichten und gewichten](references/modellplanung.md#mehransichtsvorlagen). Dort steht, welche Ansicht ein Merkmal bestimmt und wie die sichtbare Abweichung vor der Freigabe geprüft wird. Für Maßkarten und Fotos führt der Modellplan auch zur Maßprüfung am Mesh und zum Konturvergleich.

Für einen Film über mehrere Bereiche beginnt der [Produktionsablauf im Atelier](references/atelier.md) mit Konzeptvarianten und einem wiederaufnehmbaren Journal. Die Anleitung führt über Shotliste, Renderarbeiter und Tonspuren bis zum geprüften Übergabepaket.

Vor der Shotliste lassen sich [Lookkarten auf das eigene Motiv anwenden, Motivoptik berechnen, Enthüllungen messen und referenzähnliche Filmpassagen finden](references/gestaltung-index.md).

Beim Vergleich mit einem historischen Objektfoto zuerst die [Fotokamera mit unabhängigen Kontrollpunkten ausrichten](references/filmwerkstatt.md#kamera-am-foto-ausrichten). Für eine Frage zur Kontur die [Fotokante am Originalausschnitt messen](references/regie-werkzeuge.md#14--lokalen-fotoausschnitt-prüfen). Für Materialwirkung den gleichen Ausschnitt im Render und im Foto vergleichen. Eine [referenzfreie Bildkritik](references/regie-werkzeuge.md#07--automatische-prüfrollen) liefert Beobachtungen, eine Materialbestimmung braucht Quellenbelege.

| Bereich | Lokaler Einstieg |
| --- | --- |
| 00 Produktionsplanung | [Auftrag aufnehmen, Produktionsrunden und Übergabe steuern](references/produktionsrunde.md), [Filmplan und Zeitplan](references/filmwerkstatt.md), [Entwürfe nach Bildzielen](references/regie-werkzeuge.md) |
| 01 Bildgestaltung | [Lookwahl, Motivoptik, Enthüllung und Referenzabstand](references/gestaltung-index.md), [Bildaufbau und Materialwirkung](references/bildgestaltung.md), [Fotokamera ausrichten](references/filmwerkstatt.md#kamera-am-foto-ausrichten) |
| 02 Blender-Film | [Szene rendern](references/produktion.md#blender-film), [Renderzeiten messen](references/filmwerkstatt.md#renderzeiten-je-einstellung), [vorhandenen Welthimmel als EXR backen](references/regie-werkzeuge.md) |
| 03 three.js-Film | [Webszene und Bildfolge](references/web-engine.md), [Web-Baukasten und Kontaktverschattung](references/web-bauteile.md), [Licht-Bake und Film](references/web-erweiterung.md) |
| 04 Materialien und Licht | [Materialbibliothek, eigene Texturen, Lichtaufbauten und HDR-Umgebung](references/materialstudio.md), [gemeinsame Blender- und Web-Werkstoffe](references/web-bauteile.md) |
| 05 Kamera, Bewegung und Schnitt | [Schnitt und Farbkorrektur](references/produktion.md#kamera-und-schnitt), [Referenzeffekte in Shots übernehmen und Bewegung vor dem Rendern prüfen](references/regie-werkzeuge.md) |
| 06 Filmton | [Position und Entfernung abmischen](references/produktion.md#filmton), [Lautheit mastern](references/filmwerkstatt.md), [Aufnahmen suchen und Musik auf Takt schneiden](references/tonquellen.md) |
| 07 Bildkritik | [Regionale Bildkritik](references/bildkritik.md), [Blindvergleich und Bildfolge](references/abnahme.md), [Filmprüfer, CGI-Indizien, Kalibrierung und Korrekturrunden](references/kritikrunden.md) |
| 08 Atmosphäre | [Bodennebel und bewegte Bänke](references/landschaft.md), [Cycles und EEVEE vergleichen](references/atelier.md), [Atmosphäre in three.js](references/web-erweiterung.md) |
| 09 Umgebungsbau | [Fels, Wasseroberfläche und Himmel modular übernehmen](references/landschaft.md), [Bruchschalen und gekoppelte Zahnräder bauen](references/regie-werkzeuge.md) |
| 14 Modellierung | [Modellplan und Maßkontrolle](references/modellplanung.md), [Querschnittskörper, Requisitengriff, Falten und GLB-Rückvergleich](references/modellbau.md), [Formstudie](references/formstudie.md), [Passform](references/passform-engine.md), [Mehransichten und Spielbudget](references/abnahme.md), [UV-Atlas](references/materialstudio.md#backen-und-übergabe-an-spiel-engines) |
| 15 Spiel-Engine | [Unreal und Unity mit eigenständigem Windows-Player](references/enginevergleich.md), [Unreal-Filmrendering](references/unreal.md), [eigene Messregeln auf Engine-Aufnahmen anwenden](references/passform-engine.md) |
| 19 Interaktives Web-3D | [Offline-Viewer](references/web-engine.md), [Scroll, Touch, React Three Fiber, Ersatzansicht und Budgets](references/web-erweiterung.md) |

## Erster Aufruf

```text
python scripts/studio.py --help
python scripts/studio.py example arbeit/bogen.blend
python scripts/studio.py render arbeit/bogen.blend arbeit/bilder --start 1 --end 24 --scale 50
```

Für eine bestehende Szene direkt mit `render` beginnen. Für einen Film die Bildfolge mit `cut` zu einer MP4-Datei verarbeiten. Der Schnittplan ist in der [Produktionsanleitung](references/produktion.md#kamera-und-schnitt) beschrieben. Der Bediener kann alle Schritte ohne Agenten, Konto oder Netzwerk ausführen.

## Laufzeit

Die Blender-Helfer verwenden Python 3 mit Pillow sowie Blender im Hintergrund. Das Schnittwerkzeug verwendet das lokal installierte FFmpeg. `LOKALSTUDIO_BLENDER` und `LOKALSTUDIO_FFMPEG` können auf andere ausführbare Dateien zeigen. Bei Unreal und Browsern die in den Referenzen dokumentierten Hintergrundwege verwenden. Interaktive Vorschauen nur mit ausdrücklicher Zustimmung der Person am Rechner starten.

Für eine zweite Installation siehe [Werkzeuge, Versionen und Bezugsquellen](references/laufzeiten.md).
