# Lokale Filmproduktion

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten).

Ausgabepfade für neue Produkte müssen frei sein. In der installierten Version stehen dieselben Programme und Vorlagen zur Verfügung. Die Beispiele verwenden Python 3.11 mit NumPy, Pillow und SciPy sowie die bereits eingerichteten Blender- und FFmpeg-Pfade.

## Entscheidungen und Gestaltung

Für einen neuen oder übernommenen Auftrag erzeugt die [gesteuerte Produktionsrunde](produktionsrunde.md) einen Werkzeugweg, prüft den technisch unsichersten Shot zuerst und hält verwendbare Bildstände, Regienotizen, Qualitätswerte und das Rundenbudget zusammen.

`filmjournal.py` speichert den Stand in einer SQLite-Datei. Ohne ausgearbeitete Idee zeigt `ideen` drei Licht- und Kamerakonzepte mit konkreten Prüffragen. Mit `atelier.py` lassen sich die Skizzen vor der Shotliste rendern. Zur Auswahl die Fragestellung, sichtbaren Unterschiede und Entscheidung in einer Runde eintragen. Mehrere `--beleg`-Argumente sowie `--offen` und `--feedback` sind möglich. Bei einem frei formulierten Ziel erfasst die Übergabe eine technische Dateiprüfung. Die Datenschutzbestätigung umfasst die persönliche Sichtung der Inhalte. Standortfelder prüft das Werkzeug zusätzlich.

~~~powershell
python "$skill/scripts/filmjournal.py" arbeit/film.db ideen --motiv Station --wirkung Größe
python "$skill/scripts/filmjournal.py" arbeit/film.db start --ziel "Die Größe durch die Wartungstür erklären"
python "$skill/scripts/atelier.py" zimmer arbeit/tag
python "$skill/scripts/atelier.py" nacht arbeit/nacht
python "$skill/scripts/filmjournal.py" arbeit/film.db runde --frage "Ist das Material lesbar?" --variante "Tag und Nacht" --befund "Die helle Kugel zeigt die Kontur deutlicher." --entscheidung "Tageslicht" --beleg arbeit/tag/vorschau.png --beleg arbeit/nacht/vorschau.png
python "$skill/scripts/filmjournal.py" arbeit/film.db stand
python "$skill/scripts/filmjournal.py" arbeit/film.db uebergabe arbeit/tag/vorschau.png --format quer --datenschutz-geprueft
~~~

## Kulissen, Kamera und Materialien

Für einen eigenen Produktionsauftrag mit Einstellungsdauern, vorhandenen Kameras und geplantem Schnitt siehe [Briefing und Drehplan](filmwerkstatt.md#eigenes-briefing-bis-zur-blender-szene). Für selbst gesetzte Kamerafahrten akzeptiert `shotliste` im JSON neben `shots` eine optionale `fps`. Ohne diese Angabe gilt die Szenenbildrate. Position und Ziel sind Weltkoordinaten. Die Übergabe ersetzt Zwischenkeys der geplanten Kanäle im jeweiligen Shot und kontrolliert die angegebenen Posen nach der Blender-Auswertung. Ohne `--bild` zeigt die Vorschau den ersten geplanten Frame.

`atelier.py` baut editierbare Kulissen für Innenraum, Nacht, Wald, Wiese, See und Orbitalstation. `material` ergänzt Materialproben und `makro` zwei gleichartige Prüftafeln in unterschiedlichen Entfernungen. Die Weltbeleuchtung liegt als gepackte HDR-Umgebung und als EXR vor. Mit `--bild` das Vorschau-Frame wählen. In der Makrostudie verlagert sich der Fokus von 40 auf 54 Zentimeter. Eine ganze Kamerafahrt mit Schärfe, Brennweite und Belichtung kann auf eine vorhandene Perspektivkamera angewendet werden.

~~~powershell
python "$skill/scripts/atelier.py" orbital arbeit/station
python "$skill/scripts/atelier.py" shotliste arbeit/film --szene arbeit/station/film.blend --shots "$skill/templates/atelier/shots.json"
python "$skill/scripts/atelier.py" meer arbeit/wasser --welt "$skill/templates/atelier/meer.json"
python "$skill/scripts/atelier.py" orbital arbeit/gross --welt "$skill/templates/atelier/station.json"
python "$skill/scripts/atelier.py" makro arbeit/makro --bild 48
python "$skill/scripts/materialatlas.py" arbeit/atlas
~~~

Wellenlänge und Amplitude in der Weltvorlage beziehen sich auf die X-Achse in Metern. Der Messwert in `szene.json` wird an den erzeugten Netzpunkten bestimmt. Eine vergrößerte Station kann eine 2,10-m-Tür und eine 1,76-m-Figur als Größenhinweise erhalten.

Der Atlas erzeugt Farb-, Rauheits- und Emissionskarten für sechs Oberflächen mit 16 Pixeln Rand. Das Werkzeug liefert denselben UV-Mustersatz als gepackte Blender-Datei und GLB. `atlas.json` enthält auch den Vergleich von drei verkleinerten Texturstufen mit getrennt gefilterten Kacheln.

Für den direkten Vergleich mit dem Web-Fokustest erzeugt `python "$skill/scripts/atelier.py" optikvergleich arbeit/optik` dieselben Winkelgrößen, Prüffrequenzen und Fokusebenen wie `web/focus.js`. Die Tafeln stehen bei 26 und 43 cm, die Optik hat 46 mm, Sensorbreite 36 mm und Blende 1,8. Die Endstellung in Blender ist Frame 25.

## Renderauftrag und Geometriecache

~~~powershell
python "$skill/scripts/renderauftrag.py" neu arbeit/film/film.blend arbeit/job --von 1 --bis 24 --skala 65
python "$skill/scripts/renderauftrag.py" arbeiter arbeit/job --max 1
python "$skill/scripts/renderauftrag.py" status arbeit/job
python "$skill/scripts/renderauftrag.py" arbeiter arbeit/job --name A
python "$skill/scripts/renderauftrag.py" ersetzen arbeit/job --von 12 --bis 14
python "$skill/scripts/renderauftrag.py" arbeiter arbeit/job --name Nachlauf
~~~

Mehrere lokal gestartete Arbeiter dürfen auf denselben Job zugreifen. Jeder beansprucht ein Bild in einer Transaktion. Verwaiste Zuteilungen laufen nach zwei Minuten aus. Stimmen Szenen- oder Bildprüfsummen bei einer Wiederaufnahme nicht, meldet das Werkzeug die Abweichung. Ein neuer Arbeiter repariert fehlende und beschädigte Einzelbilder. Die Prognose in Arbeitersekunden verwendet bisherige vollständige Framezeiten einschließlich Blender-Start. Für einen langen Film zuerst repräsentative einfache und teure Einstellungen messen. Die Prognose setzt vergleichbare Folgeframes voraus.

Die vollständige Bildfolge erhält `job/bilder/frames.json` für Schnitt und Abnahme gegen `job/szene.blend`. Nach `ersetzen` entsteht der Bericht wieder, sobald alle Bilder fertig sind. Bei der Wiederaufnahme älterer Aufträge rendert `arbeiter` Bilder ohne Rendernachweis erneut.

Einen ruhenden Auftrag samt Ton, Regie und Journal an einen anderen Ordner oder Rechner übergeben. Auf dem Ziel müssen dieselbe Blender-Version sowie die lokalen Werkzeuge eingerichtet sein. Den vollständigen Projektordner packen, während kein Arbeiter darin schreibt. Paralleler Zugriff auf eine SQLite-Datei über eine Netzwerkfreigabe wurde nicht abgenommen.

Für eine geschichtete Zeitprognose rendert `python "$skill/scripts/renderprognose.py" arbeit/film/film.blend arbeit/prognose --je-einstellung 4` vier verteilte Stichproben je Kameraeinstellung bei der gewählten Auflösung. Die Einstellungslängen gewichten die Schätzung. Ein zusätzlicher Aufwärmframe ist gesondert ausgewiesen. Mit `--nachmessen` erhältst du den Prognosefehler gegenüber allen tatsächlichen Frames derselben Szene. Für Farmplanung kommen Workerstarts, Dateiübertragung und die verfügbare Parallelität hinzu.

~~~powershell
python "$skill/scripts/filmtransport.py" packen arbeit/projekt arbeit/produktion.zip
python "$skill/scripts/filmtransport.py" auspacken arbeit/produktion.zip arbeit/weiterarbeit
python "$skill/scripts/szenencache.py" backen arbeit/station/film.blend "$skill/templates/atelier/cache.json" arbeit/cache
python "$skill/scripts/szenencache.py" einsetzen arbeit/station/film.blend "$skill/templates/atelier/detail.json" arbeit/mit-cache --cache arbeit/cache
~~~

Der Cache friert ausgewertete Meshgeometrie am angegebenen Frame ein, einschließlich Modifikatoren. Instanzen verwenden dieselben gespeicherten Netze. Die Einstellung wählt zwischen feiner und reduzierter Geometrie. Bewegte oder verformte Teile benötigen den bewusst gewählten Zeitpunkt oder ihre ursprüngliche Animation.

## Licht und Atmosphäre überprüfen

~~~powershell
python "$skill/scripts/szenentest.py" arbeit/tag/film.blend "$skill/templates/atelier/lichtmessung.json" arbeit/lichtvergleich
python "$skill/scripts/volumenkarte.py" arbeit/tag/film.blend arbeit/ferndunst --objekt Gasdomäne --tiefe 4 --skala 55
~~~

Die Variantenliste schaltet einzelne Objektgruppen, Licht, Render-Engine, EEVEE-Brechung, Volumenschritte und Reichweite. Mit `halbieren` werden die passenden Objektnamen in zwei Gruppen geteilt, mit `tiefe` auch wiederholt. Das liefert Bilder und Zeitmessungen für jede Teilmenge. Für einen Geschwindigkeitsentscheid Messpaare wiederholen. Kompilierung und Shader-Aufwärmen können den ersten Lauf stark verlängern.

Die Volumenkarte ersetzt für eine feste Perspektive die entfernte Atmosphäre durch eine gepackte EXR-Ebene. Vordergrund kann sie verdecken. Kamerafahrten mit deutlicher Parallaxe und nahe Lichtwechsel mit dem echten Volumen rendern.

## Filmton und Endkontrolle

~~~powershell
python "$skill/scripts/tonatelier.py" bank arbeit/bank
python "$skill/scripts/tonatelier.py" suche arbeit/bank Treffer
python "$skill/scripts/tonatelier.py" mischen arbeit/ton.json arbeit/stems
python "$skill/scripts/tonatelier.py" takte musik.wav --schnitt 1.0 1.5
python "$skill/scripts/tonatelier.py" ausschnitt musik.wav arbeit/ausschnitt.wav --dauer 2 --schnitt 1.0 1.5
python "$skill/scripts/tonatelier.py" sprache sprachspur.wav filmmischung.wav
python "$skill/scripts/filmpruefung.py" referenz.mp4 film.mp4 arbeit/filmcheck.json --schnittschwelle 5 --ton-erforderlich
~~~

`"$skill/templates/atelier/ton.json"` neben den erzeugten Bankordner als `arbeit/ton.json` kopieren. Der Tonplan verwendet Sekunden, Dezibel, Meter und Stereopositionen von −1 bis +1. `pan_ende` erzeugt eine gleitende Bewegung. Die WAV-Dateien lassen sich einzeln anhören. Der Bericht nennt Stille, Spitzenpegel und Überdeckung jeder Spur. Die Taktsuche verwendet gemessene Anschläge. Taktart und Phrasenanfang müssen zum Musikstück passen. STOI vergleicht eine saubere, zeitgleiche Sprachaufnahme mit der Mischung. Die MIT-lizenzierte Python-Implementierung 0.4.1 liegt offline im Paket. [pystoi und Methodenbeschreibung](https://github.com/mpariente/pystoi)

Der Filmcheck decodiert Bild und Ton. Verglichen werden Bildgröße, Bildzahl, Zeitstempel, Länge, Schnittkandidaten, Standbilder und zuverlässig messbare Verschiebungen bei einem Analyseraster von 160 × 90 Pixeln. Pro Einstellung werden Helligkeit, Kantensignal und technische Hinweiskandidaten ausgegeben. Den Schwellenwert mit bekannten Schnitten des Referenzfilms kalibrieren. Für Überblendungen, Kamerarotation, Parallaxe oder künstlerisch gewollte Sprünge die betroffenen Frames ansehen. Technische Abweichungen führen zu Exitcode 2.
