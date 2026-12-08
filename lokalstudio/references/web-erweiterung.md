# Lesezimmer, Fokus und Web-Viewer

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples). Kopiere hierfür `"$skill/web"` als `web/` in dein Projekt und bleibe im Projektordner. Verwende eine vorhandene Web-Arbeitskopie weiter.

Im Projektordner startet `python -m http.server 8771 --bind 127.0.0.1 --directory web` den lokalen Viewer. Die mitgelieferten Browserdateien und Lichtkarten genügen für den Betrieb ohne Internet. Die Hauptansicht des eingerichteten Lesezimmers liegt unter `http://127.0.0.1:8771/?scene=interior`.

## Lesezimmer als Film

```powershell
node "web/render.mjs" arbeit/zimmer 48 24 fahrt --scene interior --profile
node "web/render.mjs" arbeit/zimmer 72 24 fahrt --scene interior --resume
node "web/render.mjs" arbeit/film 72 12 sequence --scene interior
```

Die zweite Zeile verlängert die Einstellung auf 72 Bilder. `render.json` enthält die Einstellungen und SHA-256-Werte der Quellen und Bilder. Eine Wiederaufnahme überspringt gültige Bilder, ersetzt beschädigte Bilder und lehnt geänderte Quellen oder Optionen ab. `metrics.json` gibt Zeiten einschließlich PNG-Ausgabe an. Mit `--profile` wird jede Objektgruppe einzeln ausgeblendet und ihre Wirkung auf Zeichenaufrufe, Dreiecke und synchron gemessene Bildzeit ermittelt. Alle Bildzeiten hängen von Browser, Rechner und Hintergrundlast ab.

Für eine kürzere Folge wähle einen neuen Ausgabeordner. `--resume` lehnt eine Verkürzung ab. `--scene` akzeptiert `wheel`, `interior`, `werkstatt` und `focus`.

Die dritte Zeile erzeugt die vollständige sechssekündige Beispielsequenz. Die Totale zeigt den Raum, die Nahaufnahme das Glas auf dem Tisch und die abschließende Fahrt die Einrichtung von der Gegenseite.

`web/interior.js` enthält wiederverwendbare Konstruktionen für Tische, Stuhl, Bücherregal, Bücher, gefaltete Vorhänge, Teppich, Gefäß mit Flüssigkeit, verzweigte Topfpflanze und hängende Ranke. Positionen, Anzahl, Abmessungen und Farben stehen direkt an den Konstruktoraufrufen. Mit `--omit plants`, `--omit cloth` oder einer kommagetrennten Liste lassen sich Gruppen für Vergleichsaufnahmen ausblenden.

Für eine bestehende Bildfolge erstellt FFmpeg einen H.264-Film, zum Beispiel mit `ffmpeg -framerate 24 -i arbeit/zimmer/%06d.png -c:v libx264 -pix_fmt yuv420p -movflags +faststart zimmer.mp4`.

## Licht, Glas und Luft

Das Fenster und seine Sprossen beeinflussen die echte Cycles-Beleuchtung. Sechs UV-Flächen für Boden, Wände und Decke empfangen getrennte Karten für Sonnen-/Himmelslicht und Innenlampe. Die Karten enthalten direktes und indirektes diffuses Licht und werden linear gewichtet. Glanz, Glasbrechung, Flüssigkeit und Schatten auf Einrichtungsgegenständen bleiben dynamisch. Die statischen Möbel, Pflanzen und Stoffe werfen im Bake Schatten. Änderungen dieser Geometrie erfordern neue Karten. Das kleine Beispiel verwendet LDR-Lichtkarten mit Medianfilter.

```powershell
node "web/render.mjs" arbeit/entwurf 1 24 wide --scene interior --light live --layout arbeit/raum.json
python "$skill/web/bake_room.py" arbeit/raum.json arbeit/licht --blender blender --workers 3 --size 128 --samples 192
```

Die zwölf PNG-Dateien danach nach `web/lightmaps/` in der Projektkopie kopieren. Die JSON-Belege bleiben im Arbeitsordner für Wiederaufnahme und Reparatur. Für getrennte Rechner denselben Eingabestand und einen gemeinsamen Ergebnisordner verwenden, Worker A mit `--partition 1/2`, Worker B mit `--partition 2/2`. Jede Partition verarbeitet eigene Empfänger/Lichtquellen. Die Abnahme verwendete drei lokale Prozesse und beide getrennten Partitionen auf demselben Rechner.

| Parameter | Wirkung |
| --- | --- |
| `--day 0`, `--lamp 0` | Tageslicht bzw. Innenlicht ausschalten. |
| `--omit contact,refraction,grade` | Kontaktverschattung und Sonnenschatten, physische Transmission oder ACES-Farbwiedergabe für einen Vergleich deaktivieren. `--omit ao` und `--omit shadow` isolieren die beiden Schattenbeiträge. |
| `--omit beam`, `--omit dust`, `--omit volume` | Lichtstrahl, Staubteilchen oder beide ausblenden. |
| `--steps 4` bis `48` | Dichteproben pro Sehstrahl im begrenzten Gasvolumen. Standard 16. |
| `--edge 0.16`, `--density 0.29`, `--glow 0.09` | Übergangsbreite, Dichte, leuchtender Dunst um die Lampe. |
| `--distance 18` | Maximale Integrationsentfernung. Vollständig entfernte Volumen überspringen ihren Tiefenpass. |
| `--scale 0.5` | Beide Bildabmessungen halbieren, aus 960 × 540 werden 480 × 270 Pixel. |

Der Tiefenpass begrenzt den Dunst an festen Oberflächen. Die Fensteröffnung moduliert die Dichte entlang der Sonnenrichtung. Bewegtes Gas und Staub folgen der absoluten Filmzeit. Browser und Export verwenden dieselben Parameter, etwa `?scene=interior&density=.45&steps=24`.

## Optischer Fokus

```powershell
node "web/render.mjs" arbeit/fokus 3 2 wide --scene focus --front --radius .35 --focal 46 --fstop 1.8 --focus .26 --focusEnd .43 --pullSeconds 1 --samples 16 --shutter 0
```

Die beiden Prüfkarten stehen 26 und 43 cm vor dem Sensor. Die Kamera nutzt 36 mm Sensorbreite und 46 mm Brennweite. Der Fokus zieht in einer Sekunde von links nach rechts. Jede Linsenposition nutzt eine parallele Kamera und ein verschobenes Projektionsfenster. Abstände gelten in Metern, wenn eine Szeneneinheit einem Meter entspricht. Der Standard-GLB-Viewer normiert fremde Modelle auf eine Präsentationsgröße. Für metrische Vergleiche dieselbe Skalierung, Bildbreite, Blickrichtung und Fokusebene verwenden.

## Produktansicht, Scrollen und React Three Fiber

```powershell
node "web/poster.mjs" web/mein-modell.glb
node "web/poster.mjs" web/mein-atlas.glb web/mein-atlas.jpg --top
```

Unter `?model=mein-modell.glb` zeigt der Viewer bei fehlendem WebGL die gleichnamige JPEG-Datei. `&poster=anderer-name.jpg` wählt eine eigene lokale Abbildung. Für Wasserrad und Lesezimmer sind passende Produktbilder enthalten. Die Scrollkamera wird am beschrifteten Schalter eingeschaltet. `?scroll=1` berücksichtigt die Systemeinstellung für reduzierte Bewegung. Ein horizontaler Fingerzug dreht das Modell, vertikales Scrollen bleibt verfügbar.

Die zweite Startseite `fiber.html?model=mein-modell.glb` nutzt React Three Fiber und rendert bei Änderungen. `FiberModel.jsx` exportiert die Komponente `StudioModel` für einen bestehenden R3F-Canvas. Das beiliegende Modul läuft offline. Für einen Neubau im Ordner `web/fiber-build` zunächst `npm ci --ignore-scripts`, anschließend `node build.cjs` ausführen. Die Versionsauflösung liegt in der Sperrdatei. Das Herunterladen fehlender npm-Pakete benötigt einmalig Internet.

## Lade- und Speichergrenzen

```powershell
node "web/budget.mjs" --output arbeit/budget.json --transferMiB 32 --geometryMiB 64 --textureMiB 128 --triangles 1000000 --readyMs 10000 --p95Ms 500 modell-a.glb modell-b.glb
```

Für jedes Modell startet ein eigener Browserkontext. Der Bericht enthält lokal gelesene Assetbytes ohne HTTP-Kompression, typisierte Geometriepuffer, eine RGBA-Schätzung der Materialtexturen einschließlich Mipmaps sowie Lade- und P95-Bildzeit. Die Zeitmessung umfasst zwölf Kamerapositionen mit synchroner Pixelauslese. Bei einer Grenzüberschreitung endet der Prüfer mit Status 1. Treiberallokationen, interne Renderziele und echter Speicherverbrauch eines Smartphones erfordern Messungen auf dem Zielgerät.
