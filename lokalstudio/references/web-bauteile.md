# Eigene Webkulissen und gemeinsame Werkstoffe

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Webszene aus einem Bauplan

`web/werkstatt.json` ist ein editierbarer Bauplan mit Werkbank, Hocker, Regal, Vorhang, Buch, Krug und zwei Pflanzen. Die Koordinaten sind Meter, Y zeigt nach oben. Ein eigener Film lässt sich direkt aus einer Projektdatei rendern.

~~~powershell
node "$skill/web/render.mjs" arbeit/werkstattbilder 2 12 fahrt --bauplan "$skill/web/werkstatt.json" --radius 4.6 --target "0,.85,0"
~~~

Im lokalen Viewer öffnet `?scene=werkstatt` das Beispiel. Ein Bauplan neben der HTML-Datei ist unter `?bauplan=mein-plan.json` erreichbar. Eine passende statische Ersatzansicht kann mit `&poster=mein-plan.jpg` angegeben werden.

~~~json
{
  "titel": "Pflanztisch",
  "teile": [
    {"name":"Platte","typ":"boden","breite":4,"tiefe":4,"material":"kalkstein"},
    {"name":"Arbeitstisch","typ":"tisch","breite":1.5,"tiefe":0.9,"hoehe":0.8},
    {"name":"Tischtuch","typ":"decke","breite":1.5,"tiefe":0.9,"ueberhang":0.2,"position":[0,0.8,0]},
    {"name":"Farn","typ":"pflanze","hoehe":0.6,"blaetter":14,"blattform":"lanzette","position":[0,0.82,0]}
  ],
  "ao": {"resolution":48,"samples":24,"radius":0.55}
}
~~~

`position` bezieht sich bei stehenden Teilen auf den Fußpunkt und bei der Decke auf die Tischoberfläche. `winkel` dreht in Grad um Y. `material` wählt den Werkstoff, `name` ist eine frei gewählte eindeutige Bezeichnung. Mit `--omit Farn` lässt sich ein Bauteil ausblenden.

- `stoffbahn` erzeugt mit `falten`, `faltentiefe`, `hoehe` und `breite` hängenden Stoff.
- `decke` überzieht eine rechteckige Tischfläche mit fallenden Rändern. `beutel` hat eine gefaltete Einfassung.
- `pflanze` und `ranke` erzeugen Stängel, Blattstiele, Blätter und Topf. Für die Blattform stehen `oval`, `lanzette` und `herz` bereit. `gefaess` wählt den Topfwerkstoff. Ein optionaler `pfad` aus mindestens zwei lokalen XYZ-Punkten führt den Wuchs.
- `baum` verwendet `hoehe`, `aeste`, `stamm` und `blattform`. `kabel` folgt einem `pfad` mit wählbarem `radius`.
- `tisch`, `hocker`, `regal`, `buch`, `krug`, `boden`, `block` und `kugel` ergänzen die Ausstattung. `boeden` bestimmt die Zahl der Regalböden.

Eigene three.js-Anwendungen können `buildParts(scene,plan)` oder die einzelnen Funktionen `makePart(part,materials)`, `foldedGeometry` und `leafGeometry` aus `web/bauteile.js` importieren. Die Anwendung verwendet dieselbe three.js-Instanz wie die Bauteile. Die Importmap im mitgelieferten Viewer zeigt die Einbindung.

## Kontaktverschattung

`bakeContactAO(receiver,meshes,options)` aus `web/kontakt-ao.js` tastet die Halbkugel über den UV-Flächen eines ruhenden Empfängers ab. Ein Strahl zählt, wenn er innerhalb von `radius` Metern Geometrie trifft. Nahe Treffer wirken stärker. Die Textur beeinflusst das Umgebungslicht. Dafür braucht die Szene Licht aus ihrer Umgebung. Durch `resolution` und `samples` lassen sich Detailgrad und Rechenzeit einstellen. Für jedes `boden`-Bauteil und den Boden des Lesezimmers wird die Karte beim Aufbau der Szene erzeugt. Ohne AO rendern mit `--omit ao`. Im Lesezimmer schaltet `--omit shadow` allein den Sonnenschatten aus. Der vorhandene Schalter `--omit contact` unterdrückt dort beides.

Ein eigener Empfänger braucht ein einzelnes AO-fähiges Material, Normalen und eindeutige UVs im Einheitsquadrat. Nach einer Positions- oder Formänderung neu backen. Die Funktion prüft die zum Backzeitpunkt verfügbaren Oberflächendreiecke. Bewegte Haut- und Morphverformungen erfordern zuvor ausgewertete Netze.

## Gemeinsame PBR-Bibliothek für Blender und Web

Die Bibliothek enthält Eiche, Nussbaum, Messing, Stahl, Bronze, Lackeisen, Kalkstein, Basalt, Regolith, Leinen, Wolle, Laub, Keramik, Glas, Wasser, Leuchtfugen, Fensterband, Gravur und Alabaster sowie Porträt-, Bau- und Objektmaterialien für Sahure und KV62. `materialfamilien.py liste` gibt alle aktuellen Schlüssel aus. Die lokalen Karten stammen aus prozeduralen Rezepten und dokumentierten Oberflächenaufnahmen. Das vorhandene Sechs-Felder-Atlaswerkzeug ist weiterhin für gepolsterte UV-Kacheln verfügbar.

~~~powershell
python "$skill/scripts/materialfamilien.py" liste
python "$skill/scripts/materialfamilien.py" muster arbeit/materialbibliothek
python "$skill/scripts/materialfamilien.py" zuweisen arbeit/meinmodell.blend arbeit/materialplan.json arbeit/mit-material
~~~

`muster` liefert eine Blender-Assetbibliothek mit den markierten Materialien des aktuellen Katalogs, gepackten Texturen, einer Mustertafel mit Kugeln, PNG-Vorschau und glTF-Export. `zuweisen` schreibt eine neue Blender-Datei mit objektbezogener Zuweisung am gewünschten Materialslot. Texturbasierte Materialien brauchen eine aktive UV-Karte. Der native Blender-Alabaster verwendet metrische Objektkoordinaten. Seine milchige Lichtstreuung ist im Blender-Asset enthalten. Web und glTF verwenden die kachelbare Farbprobe, Rauheit und Normalkarte. Ein Materialplan kann mehrere Objekte und Slots enthalten.

~~~json
[{"objekt":"Tischplatte","material":"nussbaum","slot":0},{"objekt":"Griff","material":"messing","slot":0}]
~~~

Für eigene Web-Meshes gibt `await makeMaterials(["nussbaum","messing"])` aus `web/werkstoffe.js` die fertigen Materialien unter ihren Namen zurück. Blender und Web verwenden dieselben Basisfarben-, Tangentennormalen- und ORM-Texturen. Im grünen Kanal steht Rauheit, im blauen Metallanteil. Leuchtfuge und Fensterband haben eine zusätzliche Emissionskarte. Transmission, Brechungsindex und Klarlack stehen gemeinsam in `web/werkstoffe.json`. Die endgültigen Bildfarben hängen zusätzlich von Beleuchtung und Farbmanagement ab. `python "$skill/scripts/materialfamilien.py" karten NEUER_ORDNER` erzeugt die Texturkarten aus den Rezepten erneut.
