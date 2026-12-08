# Passform und eigene Engine-Abnahmeregeln

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Figur an registrierte Vorlagen anpassen

~~~powershell
python "$skill/scripts/passform.py" figur.blend figur.json arbeit/angepasst
~~~

Die Foto- und Meshpunkte müssen dieselbe erkennbare Stelle bezeichnen. Der Befehl trianguliert die Zielposition aus den registrierten Ansichten, verformt die gewählten Meshes rund um die Passpunkte und speichert eine Blender-Datei und einen Messbericht. Unter `kameras` stehen relative Pfade zu den Ergebnissen von `fotokamera.py`. Alternativ kann eine orthografische Kamera zwei affine Projektionszeilen in `orthografisch_px` vorgeben. Jede Zeile multipliziert `[Welt-X,Welt-Y,Welt-Z,1]` und liefert eine Pixelkoordinate des Fotos, gemessen ab links oben.

~~~json
{
  "modus": "figur",
  "objekte": ["Kopf", "Augen"],
  "kameras": {"front": "front/kamera.json", "seite": "seite/kamera.json"},
  "radius": 0.09,
  "max_rms_px": 8,
  "marken": [
    {"name":"Nasenspitze","objekt":"Kopf","vertex":310,
     "pixel":{"front":[215,167],"seite":[265,190]}},
    {"name":"Hinterkopf","rolle":"fest","objekt":"Kopf","vertex":67},
    {"name":"Linkes Auge","rolle":"kontrolle","objekt":"Augen","vertex":18,
     "pixel":{"front":"Pupille links"}}
  ]
}
~~~

Die Zahlen und Namen im Beispiel durch die Punkte des eigenen Assets ersetzen. Ein benannter Fotopunkt wird über `points[].name` und `px` aus der entsprechenden Kameradatei gelesen. Jeder Fit-Punkt braucht mindestens zwei hinreichend unterschiedliche Blickrichtungen. Standard für den Mindestwinkel sind 5 Grad. `radius` ist der lokale Einflussradius in Blender-Welteinheiten. Man kann einen Vertex auch über `xyz_suche` und `suchtoleranz` in Weltkoordinaten auswählen. Die Indizes beziehen sich auf das ausgewertete Mesh am gewählten `frame`.

Für die Auswahl am registrierten Ausgangsbild kann die Marke beispielsweise `"bildanker":{"kamera":"front","px":[139.4,18.2],"max_abstand_px":3}` tragen. Der Bildstrahl trifft die vorderste Oberfläche des benannten Meshes. Der nächstgelegene projizierte Vertex dieses Dreiecks muss innerhalb der Pixeltoleranz liegen. Der Bericht nennt die getroffene Weltposition und den Abstand zum gewählten Vertex. Der Bildanker bezeichnet die Stelle am Ausgangsmodell. Die separaten Einträge in `pixel` markieren die Zielstelle in den Fotovorlagen. Bei orthografischen Matrizen definiert das Kreuzprodukt aus Pixel-X- und Pixel-Y-Zeile die Blickrichtung.

Fixpunkte halten registrierte Stellen fest. Eine unabhängige Kontrollmarke braucht einen eigenen Meshpunkt. Der Bericht nennt für jede Ansicht die Zielkoordinate, die Projektionen und die Fehler vor und nach dem Fit. `"max_ansicht_px":{"seite":6}` setzt zusätzlich zur gemeinsamen RMS-Grenze eine Grenze für die benannte Ansicht. Sie lässt sich für den Plan oder pro Marke angeben. Verdeckte Formen außerhalb der Messpunkte brauchen eigene Modellierungsentscheidungen.

## Separates Kleidungsmesh auf den Körper übertragen

~~~powershell
python "$skill/scripts/passform.py" arbeit/angepasst/passform.blend kleidung.json arbeit/angezogen
~~~

~~~json
{
  "modus": "kleidung",
  "koerper": "Rumpf · Passform",
  "kleidung": {"datei":"kleider.blend","objekt":"Jacke"},
  "radius": 0.65,
  "abstand": 0.004,
  "reserve": 0.002,
  "passpunkte": [
    {"stoff":{"vertex":12},"koerper":{"vertex":205},"versatz":[0.02,0,0]},
    {"stoff":{"vertex":40},"koerper":{"vertex":510},"versatz":[-0.02,0,0]},
    {"stoff":{"vertex":35},"koerper":{"vertex":307},"versatz":[0,0.02,0]}
  ]
}
~~~

Kleidung kann bereits in der Szene liegen. In diesem Fall den Dateieintrag weglassen. Für ein fremdes Kleidungsstück mindestens drei räumlich zugeordnete, nicht kollineare Punkte wählen. Sie richten Größe, Drehung und Position aus und passen die Form örtlich an. Ein bereits ausgerichtetes Mesh kann ohne Passpunkte auf Abstand gebracht werden. Der geschlossene, nach außen orientierte Kollisionskörper und das Kleidungsstück können verschiedene Topologien besitzen.

Der Löser berücksichtigt zu knapp sitzende Vertices, schneidende Stoffdreiecke und Engstellen zwischen den Flächen oder Kanten. Nahe Stofflagen werden bei der Vertexkorrektur gemeinsam nach außen bewegt. `nachbarschaft` steuert die Reichweite auf der Körperoberfläche. Die Abnahme zählt Körperüberschneidungen, Selbstschnitte zwischen Dreiecken ohne gemeinsame Vertices und degenerierte Dreiecke. `min_flaechenabstand` misst den kleinsten Abstand der triangulierten Oberflächen über alle Vertex-Fläche- und Kante-Kante-Paare im Suchbereich. `min_vertexabstand` ergänzt die Innen-/Außenprüfung. Beide müssen die geforderte Distanz erreichen.

Beide Modi speichern eine editierbare statische Meshkopie der ausgewerteten Pose. Die Ausgangsdatei bleibt erhalten. Die Ergebnisdatei enthält den Ausgangsstand ausgeblendet. Für eine animierte Produktion können die vorhandene Posenprüfung und eine eigene Rig-/Gewichtsübertragung hinzukommen. Unpassende Schnitte und fehlende Öffnungen erfordern Änderungen am Schnittmuster. Exitcode 2 meldet eine verletzte Abnahmegrenze und behält den messbaren Entwurf. Bei Konfigurationsfehlern wird kein Ergebnisordner angelegt.

## Eigene Messpunkte für Unreal- oder Unity-Aufnahmen

~~~powershell
python "$skill/scripts/engine_messung.py" messplan.json arbeit/abnahme.json
~~~

Die Eingaben sind eigene PNG-, JPEG- oder andere Pillow-lesbare Bilder oder Einzelbilder eines mit FFmpeg lesbaren Films. Quelle und Frame können pro Messung frei gewählt werden. Framenummern beginnen mit 0. Ein SHA-256-Eintrag im Messplan bindet eine Aufnahme an eine konkrete Dateifassung. Der Bericht zeichnet die tatsächlich geprüften Hashes auf. Bei einer gesperrten, abweichenden Fassung bricht das Werkzeug vor der Bildwertung ab.

~~~json
{
  "bilder": {
    "kontakt":{"datei":"sequenz.mp4","frame":18},
    "danach":{"datei":"sequenz.mp4","frame":26}
  },
  "regeln": [
    {"name":"Requisite bewegt sich nach rechts","messung":"bewegung_x",
     "bild":"kontakt","vergleich":"danach","box_xyxy":[255,120,370,212],
     "rgb_min":[125,65,0],"rgb_max":[255,248,110],"min_pixel":18,"bereich":[12,50]},
    {"name":"Türmarkierung lesbar","messung":"helligkeit","bild":"danach",
     "punkt_xy":[110,200],"radius_px":2,"bereich":[35,220]}
  ]
}
~~~

Messungen unterstützen den Grauwert von 0 bis 255, den `farbanteil` einer RGB-Maske von 0 bis 1, die mittlere absolute Kanaldifferenz `rgb_mae`, den `aenderungsanteil` oberhalb einer `kanalschwelle` und die Verschiebung `bewegung_x` oder `bewegung_y` in Pixeln. Die Bewegungsmessung vergleicht den Median der maskierten Koordinaten im angegebenen Fenster. Bei zu wenigen Treffern fällt die Regel durch. Ein Messfenster sollte genau ein gleichartig gefärbtes Ziel enthalten. Y wächst nach unten. Rechte und untere Fenstergrenze sind exklusiv. Zwei verglichene Bilder müssen gleich groß sein. Ein bestandener Lauf endet mit 0, eine verletzte Bildregel mit 2. Für eine ortsfeste Einzelfläche, einen bewegten Griff oder ein Kamerasignal gelten die im jeweiligen Projekt vereinbarten Grenzen.
