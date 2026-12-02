# Web-3D und Spiel-Engine lokal nutzen

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten). Bleibe für die Beispiele im Projektordner. Lege die Arbeitskopien `web/` und `game/` dort an.

## Interaktive Webszene

`web/index.html` zeigt das Wasserrad oder ein eigenes GLB-Modell. Der Ordner `web/vendor` enthält three.js 0.180.0, den passenden GLTFLoader und deren MIT-Lizenz. Ein lokaler HTTP-Server liefert die in der Arbeitskopie enthaltenen Dateien aus. [three.js-Installation](https://threejs.org/manual/en/installation.html) · [GLTFLoader](https://threejs.org/docs/pages/GLTFLoader.html)

```powershell
if (-not (Test-Path -LiteralPath web)) { Copy-Item -LiteralPath "$skill/web" -Destination web -Recurse }
python -m http.server 8771 --bind 127.0.0.1 --directory web
```

Die Adresse lautet `http://127.0.0.1:8771/`. Für ein eigenes Modell beispielsweise `modell.glb` in die Web-Arbeitskopie legen und `http://127.0.0.1:8771/?model=modell.glb` öffnen. Der Viewer zentriert das Modell für die Vorschau und kann seinen ersten eingebetteten Animationsclip abspielen. Metermaße bleiben in der ursprünglichen Modelldatei erhalten. Für den Offline-Austausch ein selbständiges GLB mit eingebetteten Texturen ohne Draco-/Meshopt-/KTX2-Erweiterungen exportieren.

Mit Tab erreicht man Winkel, Zoom, Einstellung und Bewegungsschalter. Für die Maus stehen Ziehen zum Drehen und Umschalttaste plus Mausrad zum Zoomen bereit. Die Bewegung startet per bewusster Eingabe. Beim Wechsel auf die Systemeinstellung „Bewegung reduzieren“ stoppt sie. Nach einer vorübergehenden WebGL-Unterbrechung ist der Kamerazustand wieder verfügbar und die Bewegung pausiert. Die Seite zeigt einen WebGL-Fehler als Text an. Beende den Server nach Gebrauch mit Strg+C. [WebGL-Kontextwiederherstellung](https://developer.mozilla.org/en-US/docs/Web/API/HTMLCanvasElement/webglcontextrestored_event)

## Kamera und Einzelbilder

Verwende die oben angelegte Web-Arbeitskopie für den Export. In `web/world.js` erzeugt `buildWaterwheel` die Geometrie, `web/scene.js` setzt Kameraposition, Blickziel und Zeit. Der Export unterstützt Totale (`wide`), Nahaufnahme (`detail`) und eine zeitgesteuerte Kamerafahrt (`fahrt`). Den Blickpunkt einer Nahaufnahme stets auf das gewählte Merkmal am eigenen Modell setzen. Für einen räumlich ausgedehnten Gegenstand reicht das Zentrum als Fokus oft nicht aus.

```powershell
node web/render.mjs arbeit/web-bilder 48 24
node web/render.mjs arbeit/fahrt 48 24 fahrt meine-szene.glb
node web/render.mjs arbeit/detail 24 24 detail --samples 8 --shutter 0.5 --aperture 0.035
```

Das erste Beispiel erzeugt zwei Sekunden Bewegung als 48 PNG-Dateien mit 960 × 540 Pixeln. Der Zielordner muss leer oder neu sein. Für die Vorschau reicht ein Sample. Bei mehreren Samples mittelt das Werkzeug die Belichtungen in linearem RGB. `--shutter` ist die Belichtungszeit als Anteil der Bilddauer. `--aperture` ist der Linsenradius in Einheiten der Vorschauszene. Mehrere versetzte Kameraansichten mit gleichem Fokusziel erzeugen eine geometrische Annäherung an Schärfentiefe. Für den fertigen Film kann die Bildfolge mit dem lokalen Filmschnitt verarbeitet werden.

Der Export nutzt Chrome oder Edge ohne sichtbares Fenster, Software-WebGL und das lokale `playwright-core`. Alle Seitendaten stammen aus der Arbeitskopie `web/` oder der angegebenen GLB-Datei. Für das unveränderte Beispiel kannst du aus dem Projektordner auch `node "$skill/web/render.mjs" arbeit/web-bilder 48 24` ausführen. Auf anderen Systemen können `STUDIO_CHROMIUM` auf eine Chromium-Datei und `STUDIO_PLAYWRIGHT` auf den lokalen Paketordner zeigen. Der interaktive Viewer selbst braucht nur den Browser. Nach jedem Export stehen Ladezeit, Dreieckszahl, Zeichenaufrufe sowie Median/P95 für die Aufnahme und das Schreiben eines PNG bereit. Die Werte sind Exportzeiten einschließlich Bildkompression.

### Licht vorberechnen

Die Metallachse reflektiert eine lokal erzeugte Studioumgebung. Die PBR-Materialrauheit steuert die Schärfe der Reflexion. Bewegte Objekte spiegeln einander dabei nicht. Das Bodenmaterial des Wasserrads verwendet zusätzlich die mit Blender Cycles gebackene Textur `floor-indirect.png`. Sie enthält den indirekten diffusen Lichtanteil von den feststehenden Lagern. Der Direktlichtanteil bleibt in three.js einstellbar. Für ein fremdes Modell wird die Beispiel-Lightmap ausgelassen. [three.js-Materialeigenschaften](https://threejs.org/docs/pages/MeshStandardMaterial.html) · [Cycles-Baking](https://docs.blender.org/manual/en/latest/render/cycles/baking.html)

```powershell
blender --background --factory-startup --threads 3 --python-exit-code 1 --python "$skill/web/bake_light.py" -- arbeit/boden.png
blender --background --disable-autoexec meine-szene.blend --python-exit-code 1 --python "$skill/web/bake_light.py" -- arbeit/wand.png --object Wand --size 512 --samples 64
```

`blender` steht für die lokale Blender-Datei. Der Empfänger braucht eine aktive, überlappungsfreie UV-Karte. Der Helfer speichert nur das neue PNG. Für eigene Szenen dessen UVs im Webmaterial dem Lichttexturkanal zuordnen. Bei Änderungen an Beleuchtung oder statischer Geometrie neu backen.

## Spielszene in Godot

`game/project.godot` lädt eine eigenständige 3D-Szene mit Kamera, Licht, Untergrund und einem bewegten Rad. `game/waterwheel.gd` enthält Geometrie und Animation. Zum Ändern des Tempos dient `radians_per_second`. Das optionale Feld `imported_scene` in `main.tscn` ersetzt das erzeugte Rad durch ein importiertes Modell.

```powershell
if (-not (Test-Path -LiteralPath game)) { Copy-Item -LiteralPath "$skill/game" -Destination game -Recurse }
$godot = (Get-Command godot -ErrorAction Stop).Source
& $godot --headless --path game --fixed-fps 60 --quit-after 180 -- --studio-test
```

Der Test lädt die gesamte Szene. Nach zwölf Physikschritten prüft er Meshes, aktive Kamera und eine messbare Drehung. Für Assets aus Blender zunächst `.glb` mit eingebetteten Materialien und passendem Ursprung in die Arbeitskopie von `game/` exportieren. Dann im Projektordner `& $godot --headless --path game --import` ausführen. Als `PackedScene` in `game/main.tscn` eintragen und über `imported_scene = ExtResource("…")` dem Rad zuweisen. Den Test erneut ausführen und die ausgegebene Meshzahl mit dem Modell vergleichen. Kamera und Beleuchtung anschließend anhand eines tatsächlichen Renderbildes im Zielprojekt beurteilen. [Godot-Kommandozeile](https://docs.godotengine.org/en/stable/tutorials/editor/command_line_tutorial.html)

Die portable Windows-Laufzeit stammt aus dem offiziellen Godot-Release 4.5.1. Der SHA-256-Wert des heruntergeladenen ZIP-Archivs war `defccc78669e644861b4247626b01ae362cd9f23975edf19c8bfd2eb1f6a1783`. [Godot-Release](https://github.com/godotengine/godot-builds/releases/tag/4.5.1-stable) · [Godot-Lizenz](https://godotengine.org/license/)

Für eine Zwischensequenz beim selben Start hinter `--studio-test` zusätzlich `--studio-cutscene` angeben. In der Godot-Szene schaltet `play_cutscene` den gleichen Ablauf ein. Die Kamera fährt in der Totalen vor und wechselt bei 2,0 Sekunden auf eine Nahaufnahme. Beide Einstellungen werden mit der Physikzeit ausgewertet.

## Unity-Import aus Blender

```powershell
python "$skill/scripts/engine_unity.py" arbeit/modell.fbx arbeit/neues-unity-projekt
```

Das Werkzeug legt ein eigenes Projekt mit leerem Paketmanifest an. Der installierte Editor importiert die FBX im Batchmodus ohne Grafikfenster, erzeugt Kamera und Licht, speichert `Assets/StudioScene.unity` und lädt die Szene erneut. `studio-result.json` enthält Unity-Version, Renderer, Dreiecke und Abmessungen in Unity-Einheiten. `studio-unity.log` enthält Import- und Lizenzdiagnosen. Ein vorhandenes Projekt bleibt unangetastet. Bei mehreren Installationen bevorzugt der Helfer die höchste gefundene Versionsnummer. `LOKALSTUDIO_UNITY` kann auf einen bestimmten Editor zeigen. Unity braucht eine gültige lokale Aktivierung und Zugriff auf seinen Lizenzdienst. Godot steht als freie Engine zur Verfügung. [Unity-Batchmodus](https://docs.unity3d.com/6000.0/Documentation/Manual/EditorCommandLineArguments.html)

## Roblox-Modell lokal erzeugen

```powershell
blender --background --disable-autoexec bauwerk.blend --python-exit-code 1 --python "$skill/scripts/engine_roblox.py" -- arbeit/bauwerk.rbxmx
```

Der Helfer übergibt Blender-Quader an den freien lokalen Rojo-Compiler und erzeugt ein natives Modell mit verankerten Block-Parts. Das Ziel kann lesbares `.rbxmx` oder binäres `.rbxm` sein. Weltposition, Drehung, Größe und einfache Materialfarbe bleiben erhalten. Die Voreinstellung rechnet mit 0,28 m pro Stud. Bei abweichender Projektkonvention `--metres-per-stud` setzen. `--selected` begrenzt den Export auf ausgewählte Meshes. [Roblox-Maße](https://create.roblox.com/docs/physics/units) · [Rojo-Datentypen](https://rojo.space/docs/v7/properties/)

Beliebige Meshes kann der Helfer mit `--bounds` als ausdrücklich benannte Hüllquader für Kollision oder Blockout übertragen. Ohne diese Option meldet er nicht darstellbare Formen. Für die tatsächliche komplexe Oberfläche ist der FBX-/Mesh-Import in Roblox Studio ein eigener Arbeitsschritt. Der lokale Weg erzeugt Modelldateien ohne Anmeldung oder Veröffentlichung. Als Laufzeit ist Rojo 7.7.1 über `LOKALSTUDIO_ROJO` oder den Suchpfad erreichbar. Die SHA-256-Prüfsumme des offiziellen ZIP-Archivs ist `d4dfa3493a1613a43fc87312d6dac660d7c8bf38e6a99aa5dcd0d26154ba0b82`. [Rojo-Release](https://github.com/rojo-rbx/rojo/releases/tag/v7.7.1) · [Roblox-Exportvorgaben](https://create.roblox.com/docs/art/modeling/export-requirements)

## Hier geprüfte Ergebnisse

- **Web.** Chrome erzeugte ohne sichtbares Fenster drei unterschiedliche PNGs mit je 960 × 540 Pixeln. Der Vergleich bestätigte Bewegung im Bildbereich des Rads. Der Wechsel auf −50° änderte das Kamerabild und den beschrifteten Winkel. Start und Stopp änderten Schaltzustand und Statustext.
- **Engine.** Godot 4.5.1 bestätigte 25 Rad-Meshes und −0,160 Radiant nach zwölf Physikschritten. Eine zusätzlich in Blender 5.3 erzeugte GLB-Testkugel wurde in einer frischen Projektkopie importiert, geladen und mit einem Mesh und derselben Drehung geprüft. Der Godot-Test belegt Szene, Import und Laufzeitverhalten. Er liefert kein Renderbild der Engine.
- **Web-Erweiterungen.** Zwölf unterschiedliche Bilder der Kamerafahrt, ein eigenes GLB und eine Nahaufnahme mit vier Belichtungen liefen lokal. Im Lauf mit zwölf Frames waren 2.182 Dreiecke und 31 Zeichenaufrufe aktiv. Die Seite war nach 817 ms bereit. Median und P95 des PNG-Exports betrugen bei Software-WebGL 86 und 315 ms. Diese Werte beschreiben diesen Lauf. Ziehen, Scrollzoom, das Pausieren beim Wechsel auf reduzierte Bewegung sowie Kontextverlust und Wiederherstellung wurden im isolierten Browser geprüft. Er verzeichnete null Anfragen an fremde Adressen.
- **Spiel-Engines.** Die Godot-Zwischensequenz erreichte nach 150 Physikschritten die Nahaufnahme. Unity 6000.6.2f1 importierte aus Blender einen Würfel mit einem Renderer, zwölf Dreiecken und Abmessungen von 2 × 2 × 2 Einheiten. Bei beiden wurde der Engine-Zustand geprüft. Für die Bildgestaltung ist ein zusätzlicher Zielrender erforderlich.
- **Roblox-Übergabe.** Ein um 90° gedrehter Quader wurde im von Rojo erzeugten XML mit 2 × 3 × 4 Studs, Position (5, 2, −10) und der erwarteten Rotationsmatrix bestätigt. Eine Kugel wurde im Normalmodus abgewiesen und mit expliziter Hülloption als »Hülle Kugel« ausgegeben. Eine Roblox-Studio-Spielsitzung gehörte nicht zu diesem Offline-Test.
