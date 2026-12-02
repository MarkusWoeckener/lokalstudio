# Bildziele, Einzelkritik und Referenzregie

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten).

Alle Befehle laufen aus dem Lokalstudio-Paketordner. Die Windows-CPU-Bildprüfung verwendet lokal llama.cpp und Qwen3-VL-2B-Instruct. Für einen anderen Rechner richtet `python "$skill/scripts/bildpruefer_setup.py" --ziel PFAD` die gepinnte Laufzeit und beide Modellteile einmalig mit SHA-256-Kontrolle ein. Den neuen Pfad über `LOKALSTUDIO_VISION` oder `--laufzeit` wählen. Danach läuft die Inferenz offline. Die Modellgewichte umfassen rund 1,55 GB. [Modell und Lizenz](https://huggingface.co/Qwen/Qwen3-VL-2B-Instruct-GGUF) · [llama.cpp](https://github.com/ggml-org/llama.cpp)

## 00 und 01 · Entwürfe nach Bildzielen auswählen

~~~powershell
python "$skill/scripts/bildregie.py" entwurf "$skill/templates/atelier/bildziele.json" arbeit/entscheidung tag.png nacht.png
~~~

Der Zielplan kombiniert gewichtete Messbereiche und frei formulierte visuelle Ja-/Nein-Fragen. Jede Bildregion hat normierte Koordinaten x, y, Breite, Höhe von links oben aus. Nutzbare Messgrößen sind Helligkeit, Kontrast, Kantensignal, Wärme sowie der Anteil weiß oder schwarz abgeschnittener Pixel. Eine Gewichtung von 2 zählt doppelt. Der Bericht zeigt für jeden Entwurf die Einzelbefunde, die gewichtete Zielerfüllung und auch einen möglichen Gleichstand. Das Ergebnis ist an die angegebenen Ziele gebunden. Ein visueller Modellbefund kann sich irren.

## 01 und 05 · Referenzeffekte in eine Shotliste übertragen

~~~powershell
python "$skill/scripts/bildregie.py" referenzregie referenz.mp4 arbeit/regie --bildanalyse
python "$skill/scripts/atelier.py" shotliste arbeit/film --szene kulisse.blend --shots arbeit/regie/shots.json
~~~

Schnittzeiten, längere gerichtete Bildbewegung, einzelne Lichtimpulse und kontinuierliche Helligkeitswechsel gehen mit Messwerten in den Bericht ein. Lichtbewegung und Helligkeitsänderungen erhalten entsprechende Schlüsselpunkte. Die optionale Bildanalyse ergänzt für jede Einstellung eine sichtbare Gestaltungsidee samt Beleg am tatsächlich extrahierten Einzelbild. `--basis kamera.json` setzt Startposition, Zielpunkt, Brennweite, Schärfe und Belichtung (`camera, position, target, lens, focus, ev`). Die Standardeinstellung verwendet „Filmkamera“. Ein Schwenk, eine Kamerafahrt und ein bewegtes Motiv können ähnliche Bildbewegungen erzeugen. Die vorgeschlagenen Kameraschlüssel sind ein editierbarer Entwurf. Sehr kurze oder ähnlich aussehende Einstellungen anhand der Zeitmarken kontrollieren.

## 02 · Vorhandenen Blender-Welthimmel backen

~~~powershell
python "$skill/scripts/szenenwerkzeug.py" himmel eigene-szene.blend arbeit/himmel --breite 1024 --bild 36
~~~

Der Befehl wertet die bestehende aktive World am gewählten Frame mit einer 360°-Kamera aus und schreibt ein lineares 32-Bit-EXR im Seitenverhältnis 2:1. Objekte, Compositing und Sequencer sind für diesen Hintergrund-Pass ausgeblendet. Die Ausrichtung lässt sich als equirektanguläre Umgebungstextur wiederverwenden. Von der Kamera unabhängige Lichtpfade und Reflexionsvarianten eines richtungsabhängigen World-Shaders können eine eigene Einstellung benötigen.

## 05 · Bewegungen ohne Render prüfen

~~~powershell
python "$skill/scripts/szenenwerkzeug.py" bewegung eigene-szene.blend bewegungsplan.json arbeit/vorpruefung
~~~

Beispiel für einen Plan:

~~~json
{"von":1,"bis":48,"objekte":["Wagen"],"schnitte":[25],"regeln":{"@kamera":{"min_weg_m":0.3},"Wagen":{"max_bildschritt_px":20,"im_bild":true,"min_drehung_grad":5}}}
~~~

Pro Frame liest das Werkzeug die ausgewerteten Welttransformationen, die aktive Kamera und die Projektion der gewählten Objektursprünge aus. Kameramarken und zusätzliche deklarierte Schnitte trennen die Sprungprüfung. Zulässig sind Mindestweg und -drehung sowie Obergrenzen für Schrittweite, Drehung und Pixelsprung. Der Statuscode 2 und die Bildnummern kennzeichnen Regelverletzungen. `im_bild` prüft den Objektursprung innerhalb des Kamerabereichs. Verdeckung, Schatten und das tatsächlich sichtbare Mesh beurteilt der Bildtest.

## 07 · Automatische Prüfrollen

~~~powershell
python "$skill/scripts/bildregie.py" einzelkritik render.png arbeit/kritik
python "$skill/scripts/bildregie.py" panel blindplan.json arbeit/prüfrunde
~~~

Eine Einzelkritik braucht genau ein Bild. Gestaltung, Realismus und Detail werden in getrennten lokalen Modellprozessen beurteilt. Mit `--region 0.3 0.2 0.4 0.6` begrenzt man die Betrachtung auf einen Ausschnitt. Die drei Beobachtungen in `befund.json` sind maschinelle Vorschläge. Historische Identität, Maße und Werkstoffe mit den eigenen Vorlagen belegen.

Das Panel nutzt ein [Blindmanifest mit optionalen Mindestwerten und Ausschnitten](abnahme.md#automatische-abnahme-einzelner-fassungen). Es vergleicht eine Vorlage mit einem oder mehreren Kandidaten. Jede Rolle beschreibt zuerst das sichtbare Referenzmerkmal und beurteilt dann die anonymisierten Kandidaten getrennt. `runde` enthält die tatsächlich gezeigten Ausschnitte und Einzelbelege. `befund.json` nennt für jede Fassung erfüllte, verfehlte und unklare Kriterien. Mit `--verbindlich` erhält eine blockierte Prüfrunde Exitcode 2.

## 09 · Aufgebrochene Schale und gekoppeltes Stirnradgetriebe

~~~powershell
python "$skill/scripts/szenenwerkzeug.py" mechanik "$skill/templates/atelier/mechanik.json" arbeit/mechanik
~~~

Der Plan steuert den Öffnungswinkel der Bruchschale, ihren Radius, die Wandstärke und die Abtastung. Die offenen Ränder besitzen echte Wandflächen. Das Zahnradgetriebe nimmt eine Folge von Zähnezahlen auf. Modul, Breite und Bohrung sind in Metern angegeben. Der Generator berechnet Zahnflanken mit 20° Eingriffswinkel, Achsabstände und gegenläufige Übersetzungen. Das erste Rad treibt die folgenden über Blender-Treiber an. Das Modell dient der 3D-Gestaltung und Bewegungsprüfung.

## 14 · Lokalen Fotoausschnitt prüfen

~~~powershell
python "$skill/scripts/fotokante.py" foto.jpg konturplan.json arbeit/kontur
~~~

`punkte_px` führt das Werkzeug grob am gewünschten Fotoabschnitt entlang. Zwischen den Punkten sucht es entlang der lokalen Normalen nach einer zusammenhängenden Bildkante. Optional sind `suchradius_px`, `abstand_px`, `min_gradient`, `richtung` (beide, hell, dunkel) und `masken` als Zuordnung von Variantennamen zu registrierten Maskendateien. Weiß bezeichnet dabei die Modellfläche. Foto und Masken müssen denselben Ausschnitt und dieselbe Perspektive haben. Eine höher aufgelöste Maske ist möglich. Die Ausgabe enthält Fotopunkte, Kantenstärke, signierte Abstände, Median, P95, Maximum und eine visuelle Kontrolle. Eng benachbarte Kanten wie Ohrkante und Einlage können sich verwechseln. Schwache Kanten sind markiert.
