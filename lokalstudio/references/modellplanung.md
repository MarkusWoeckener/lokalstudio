# Modellierung nach Maßkarte und Foto

## Ein Modell vor dem Bau planen und danach vermessen

`modellplan.py` ordnet eigene Arbeitsschritte nach ihren Abhängigkeiten. In jedem Schritt lassen sich Quellen, gestalterische Annahmen, Sollmaße und eine offene Sichtfrage festhalten. Derselbe Plan dient später zur Messung an einer Blender-Datei.

~~~text
python scripts/modellplan.py stuhl.json arbeit/planung
python scripts/modellplan.py stuhl.json arbeit/messung --szene stuhl.blend
~~~

~~~json
{
  "ziel": "Stuhl nach Maßkarte und Seitenfoto modellieren",
  "quellen": {"Karte": {"datei": "masskarte.jpg", "fundstelle": "Höhenangabe"}},
  "schritte": [
    {"name": "Grundform", "arbeit": "Außenhöhe einstellen", "quellen": ["Karte"],
     "masse": [{"name": "Höhe", "objekte": ["Stuhl"], "richtung": [0,0,1],
                "soll_cm": 71, "toleranz_cm": 0.1}]},
    {"name": "Rückenlehne", "nach": ["Grundform"], "arbeit": "Profil ausarbeiten",
     "annahme": "Verdeckter Querschnitt ist geschätzt",
     "sichtfrage": "Trifft die obere Kante das Profil der Seitenaufnahme?"}
  ]
}
~~~

Die Maßprüfung projiziert die ausgewerteten Mesh-Vertices auf eine frei gewählte Richtung in Weltkoordinaten und misst die Spanne zwischen den äußeren Punkten. Mehrere Objekte bilden gemeinsam ein Maß. Elterntransformationen, ausgewertete Modifikatoren, der gewählte Frame und die Längeneinheit der Szene gehen ein. Bei Einheiten „Keine“ gilt eine Blender-Einheit als ein Meter. Eine gedrehte Baugruppe braucht eine entsprechend gedrehte Messrichtung. Instanzgeometrie in Geometry Nodes vor der Messung in einem Arbeitsmodell realisieren. Textbericht und JSON unterscheiden geplante Maße, Messbefunde und offene Sichtfragen. Eine Maßüberschreitung liefert Exitcode 2. Ein optionales `sha256` am Quelleneintrag bindet Folgeprüfungen an dieselbe Dateifassung.

## Ausgerichtete Kamera und sichtbare Objektkontur

Für eine flache Tafel, einen Reliefgrund oder eine maßstäbliche Ebene akzeptiert die [Fotoausrichtung](filmwerkstatt.md#kamera-am-foto-ausrichten) vier verschiedene Passpunkte in der Ebene bei bekannter effektiver Brennweite in Pixeln. Die Punkte müssen eine Fläche aufspannen. Mindestens eine zurückgehaltene Kontrollmarke prüft die Lösung. Ein räumliches Objekt mit unbekannter Brennweite braucht weiterhin mindestens sechs räumlich verteilte Passpunkte. Mit `--max-kontrollfehler-px 3` darf jede Kontrollmarke höchstens 3 Pixel abweichen. Bei Überschreitung bleiben Bericht und Kontrollrender verfügbar, der Aufruf endet mit 2. Die Grenze ist projektspezifisch.

~~~text
python scripts/fotomaske.py arbeit/ausrichtung/fotokamera.blend arbeit/ohrmaske --objekt Ohr --faktor 2
python scripts/fotokante.py museum.jpg ohrkontur.json arbeit/kantenpruefung
~~~

Die Maske zeigt das mit der aktiven Kamera sichtbare benannte Objekt. Weitere `--objekt`-Argumente bilden eine gemeinsame Kontur. Eine davorliegende Fläche verdeckt das Ziel. `--frame`, `--kamera` und `--ebene` wählen Zeitpunkt, Kamera und Render-Ebene. Das Verfahren behandelt Geometrie als deckend, mit scharfer Momentaufnahme. Transparente Materialien, optische Unschärfe, Compositing und nachträgliche Bildausschnitte erfordern einen passenden separaten Vergleich. Der Bericht enthält Kamera, Maskengröße, Anzahl sichtbarer Pixel und Prüfsummen von Szene und Maske.

~~~json
{
  "punkte_px": [[34,21],[31,32],[29,43]],
  "masken": {"Ohr": "arbeit/ohrmaske/maske.png"},
  "abnahme": {"min_anteil": 0.95, "masken": {"Ohr": {"p95_px": 2}}}
}
~~~

Punkte beziehen sich auf das EXIF-ausgerichtete Foto. Der Mindestanteil gibt an, welcher Teil der geführten Kontur genügend Bildgradient aufweisen muss. Die optionale Grenze `p95_px` prüft das 95. Perzentil der absoluten Distanz zur Maskengrenze. Auch `median_px` und `max_px` sind zulässig. Ein positiver signierter Median bedeutet, dass die Fotopunkte überwiegend außerhalb der Modellmaske liegen. Messung und Entscheidung stehen getrennt im Bericht. Ohne erkennbare Kante oder bei verfehlter Vorgabe lautet der Exitcode 2. Für eine transparente Maske einen Eintrag wie `{"datei":"ohr.png","kanal":"alpha"}` verwenden. `foto_sha256` im Plan und `sha256` am Maskeneintrag ermöglichen die Prüfung auf ausgetauschte Bilder.
