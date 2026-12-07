# Lokalstudio – welches Werkzeug für welche Aufgabe?

[English](TOOLS.md)

Nutze Lokalstudio, wenn du mit lokalen Modellen, Fotos, Bildfolgen oder Tonaufnahmen etwas herstellen oder überprüfen möchtest. Öffne in deinem Agenten den Ordner mit deinem Material. Nenne den Skill Lokalstudio, nenne die Dateien und beschreibe das gewünschte Ergebnis. Die Werkzeugnamen brauchst du nur, wenn du selbst in der Konsole arbeitest.

## Vier typische Aufträge

- **Ich habe ein Foto und Maße.** „Nutze den Skill Lokalstudio. Erstelle aus tor.jpg und masse.csv einen Modellplan für den Torbogen. Ordne jedes Sollmaß seiner Quelle zu und liste die Maße auf, die für eine Seitenansicht fehlen.“ Ergebnis ist zunächst ein prüfbarer Bauplan. Ein Foto allein legt die Tiefe verdeckter Flächen nicht fest.
- **Ich habe ein Modell und möchte seine Form prüfen.** „Nutze den Skill Lokalstudio. Vergleiche die linke Außenkante in figur.blend mit fundfoto.jpg. Prüfe zuerst, ob genügend gemeinsame Bild- und Modellpunkte für die Kameraausrichtung vorliegen. Zeige die überlagerte Kontur und nenne die Abweichung in Pixeln.“ Dafür muss dieselbe Kante im Foto und in der Modellansicht sichtbar sein.
- **Ich möchte zwei Materialien beurteilen.** „Nutze den Skill Lokalstudio. Zeige die Wand aus raum.blend einmal als Kalkstein und einmal als Sandstein. Behalte Kamera und Beleuchtung bei. Liefere zwei gleich große Detailbilder.“ So kannst du Oberfläche und Farbe direkt vergleichen.
- **Ich brauche einen Film aus vorhandenem Material.** „Nutze den Skill Lokalstudio. Schneide die PNG-Bildfolge im Ordner rundgang mit 24 Bildern pro Sekunde. Lege atmo.wav darunter und liefere eine MP4-Datei.“ Bei einer fertigen Bildfolge kannst du unmittelbar mit dem Schnitt beginnen.

## Modellieren und mit Quellen vergleichen

- **`modellplan.py`** ordnet Quellen, Annahmen und Sollmaße in einem Modellplan. Am fertigen Blender-Modell prüft es die vorgesehenen Abmessungen.
- **`modellbau.py`** baut technische Formen aus Querschnitten, richtet Requisiten am Griff aus und prüft den Rückimport einer GLB-Datei.
- **`formstudie.py` und `passform.py`** erzeugen eine Grundform aus zwei aufeinander abgestimmten Silhouetten oder passen ein vorhandenes Mesh an vorgegebene Ansichten an.
- **`fotokamera.py`** richtet die Blender-Kamera anhand markierter Punkte aus, die im Foto und am 3D-Modell bekannt sind. Zusätzliche Kontrollpunkte dienen zur Prüfung der Ausrichtung.
- **`fotomaske.py` und `fotokante.py`** erzeugen die sichtbare Silhouette ausgewählter Modellteile und messen ihren Abstand zur entsprechenden Fotokante.
- **`studio.py asset`** vermisst die Modellgeometrie. Auf Wunsch exportiert es ein GLB und Ansichten zur Kontrolle.

## Materialien, Beleuchtung und Standbilder

- **`materialfamilien.py` und `look.py`** weisen Modellteilen Werkstoffe zu und richten Licht für Vergleichsbilder ein. **`bake_asset.py`** überträgt die Oberfläche eines statischen, undurchsichtigen Modells auf einen Texturatlas für den GLB-Export. **`game_asset.py`** macht aus einem detaillierten Modell ein GLB innerhalb eines Dreiecksbudgets oder einer Abweichungstoleranz und berichtet Abweichung, Texturgrößen und einen Vergleich mit gleichen Kameras. Mit `--plan` erzeugt es das Spielmesh aus dem eigenen Bauplan des Modells neu, innerhalb von Toleranzen für außen, innen, Pfad und Querschnitt.
- **`bildentwurf.py`** hilft bei der Wahl von Bildwirkung, Brennweite und Schärfe vor der Aufnahme. **`landschaft.py`** baut eine modulare Küstenszene, **`szenenwerkzeug.py`** prüft unter anderem geplante Bewegungen vor dem Rendern.
- **`studio.py example`** erzeugt die bearbeitbare Bogen-Beispielszene. **`studio.py render`** rendert mit Blender eine vorhandene Szene als Einzelbild oder PNG-Folge. **`studio.py views`** nimmt dasselbe Modell aus benannten Szenenkameras auf.
- **`studio.py compare`** legt zwei gleich große Bilder nebeneinander und berechnet die mittlere Farbabweichung. **`critique.py`** vergleicht einzelne Bildregionen bei gleichem Ausschnitt. Ein Pixelunterschied kann auch durch Licht, Material oder Kamera entstehen.
- **`abnahme.py`** bereitet Blindvergleiche, Bildfolgen- und Modellprüfungen vor. **`bildregie.py`**, **`cgipruefung.py`** und **`kritikfolge.py`** unterstützen Bildkritik, die Prüfung benannter visueller Merkmale und den Vergleich mehrerer Korrekturrunden.

## Film, Ton und Übergabe

- **`atelier.py` und `produktion.py`** setzen Einstellungen aus einer Shotliste um, rendern Varianten und unterstützen die Montagevorbereitung. **`filmjournal.py`** hält Auftrag, Entscheidungen und Abnahmen über mehrere Sitzungen fest.
- **`renderprognose.py`** schätzt die Renderdauer anhand von Probebildern. **`szenentest.py`** misst Renderzeiten verschiedener Szenenvarianten. **`renderauftrag.py`** verteilt Einzelbilder an Renderprozesse.
- **`tonatelier.py`** durchsucht lokale Geräusche, mischt Tonspuren und sucht Schnittpunkte im Takt. Über seine Quellensuche kann es auch frei lizenzierte Aufnahmen von Wikimedia Commons beziehen.
- **`studio.py cut`** setzt Bildfolgen und Tonspuren nach einem Schnittplan mit FFmpeg zu einer MP4-Datei zusammen.
- **`filmpruefung.py`** vergleicht zwei fertige Filmschnitte, unter anderem Einstellungsdauer und Bewegung. **`filmstreifen.py`** entnimmt Einzelbilder mit ihren tatsächlichen Wiedergabezeiten. **`referenzabstand.py`** findet visuell ähnliche Passagen in zwei Filmen.
- **`filmtransport.py`** packt und prüft einen Produktionsordner für einen weiteren Renderrechner. **`filmabgabe.py`** bereitet eine Ausgabefassung und den dazugehörigen Beitragsentwurf vor.

## Interaktive Ansicht und Spiel-Engines

- **three.js-Viewer (`web/index.html`)** zeigt ein lokales GLB im Browser. Blickwinkel, Zoom und Animation lassen sich per Tastatur bedienen. Beispielauftrag: „Bereite für fundstueck.glb eine lokale drehbare Ansicht vor und gib mir die Adresse.“
- **`web/render.mjs`** exportiert aus der Webszene eine PNG-Folge. **`web/poster.mjs`** erzeugt ein Vorschaubild. **`web/budget.mjs`** prüft Modelle unter anderem auf Übertragungsgröße, Dreieckszahl und Darstellungszeiten.
- `unreal_route.py` zeichnet die aktive Spielerkamera auf einem gemeldeten Weg auf. `compare_routes.py` vergleicht die Fehlerstelle und den gesamten Weg zwischen zwei Projektständen. [Anleitung zum Spielerweg](lokalstudio/references/enginevergleich.md#einen-gemeldeten-spielerweg-wiederholen)
- **`unreal_render.py`** rendert eine vorhandene Unreal Level Sequence mit einer Movie-Render-Queue-Vorgabe. **`engine_unity.py`** importiert und prüft ein FBX in einem neuen Unity-Projekt. **`engine_roblox.py`** überträgt geeignete Blender-Geometrie über Rojo als Roblox-Blockteile. **`game/project.godot`** ist die mitgelieferte spielbare Beispielszene für Godot.

## Werkzeuge direkt aufrufen

Führe die Befehle im Projektordner aus und setze `$skill` auf den Installationspfad. `py -3.11 "$skill/scripts/studio.py" --help` zeigt die zentralen Befehle. `py -3.11 "$skill/scripts/studio.py" render --help` zeigt die Renderoptionen. `py -3.11 "$skill/scripts/look.py" swatches materialstudio.blend` erzeugt eine Blender-Datei mit sechs Materialproben. Wähle einen freien Ausgabenamen. [Fachanleitungen und Einrichtung](lokalstudio/SKILL.de.md#fachbeispiele-vorbereiten)
