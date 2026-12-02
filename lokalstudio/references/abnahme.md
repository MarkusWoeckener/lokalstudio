# Bildkritik und Modellabnahme

[PowerShell im Projektordner vorbereiten](../SKILL.de.md#fachbeispiele-vorbereiten).

Alle Befehle laufen lokal mit Python, Pillow und NumPy. Der Modelltest verwendet Blender im Hintergrund. Für die Ausgabe einen neuen Zielpfad wählen.

## Fachprobe nach einer Beanstandung

1. Die gespeicherte Korrekturfassung öffnen und zuerst das beanstandete Bild mit der ursprünglichen Prüfkamera wiederholen. Bildnummer oder Pose, Brennweite, Ausschnitt, Licht und Ausgabegröße vom Ausgangsbild übernehmen. Für direkte [Einzelbilder aus benannten Kameras](filmwerkstatt.md#einzelbildvarianten-und-renderübergabe) eignet sich `studio.py views`. Hängt der Befund etwa vom Compositing ab, denselben Produktionsweg wie beim Ausgangsbild verwenden. Der [Produktionsablauf](produktion.md) beschreibt den Rendernachweis.
2. Ausgangsbild und neues Einzelbild an der beanstandeten Stelle vergleichen. Bleibt wegen Verdeckung, Tiefe oder Kontakt eine Frage offen, gezielt einen benachbarten Blickwinkel ergänzen, aus dem die fragliche Stelle sichtbar ist. Bleibt der Befund unklar oder besteht der Mangel fort, die Frage offenhalten und die nächste Korrektur wieder mit der ursprünglichen Kamera prüfen.
3. Als **Teilbefund** festhalten, welches Merkmal in welcher Ansicht geklärt ist und was offenbleibt. Im [Journal](atelier.md#entscheidungen-und-gestaltung) lassen sich mit `runde` die Vergleichsbilder als Belege und der sichtbare Befund erfassen. Bei einem [Produktionsauftrag](produktionsrunde.md) die zugehörige Regienotiz erst nach Klärung mit dem Korrekturbild abschließen. Dazu bei `probe` die Notiznummer mit `--erledigt` angeben.

Erst wenn die Beanstandung geklärt ist, die vereinbarte Vollserie aus derselben Korrekturfassung erzeugen. Die **Gesamtfreigabe** setzt die Prüfung aller vereinbarten Ansichten und Kriterien voraus.

### Einen Oberflächenfleck im Einbau prüfen

Die verdächtige Fläche im eingebauten Zustand aufnehmen. Anschließend nur das betroffene Objekt einblenden und die Aufnahme mit derselben Objekttransformation, Kamera und Beleuchtung wiederholen. Verschwindet der Fleck, verdächtige Nachbarteile einzeln wieder einblenden, bis er zurückkehrt. Zur Gegenprobe in der vollständigen Baugruppe nur diesen Nachbarn ausblenden. Im Schnitt durch beide Meshes auf Durchdringungen oder nahezu deckungsgleiche Flächen prüfen. Bleibt der Fleck bei vollständig ausgeblendeten Nachbarteilen sichtbar, Materialzuweisung und Schattierung am betroffenen Objekt untersuchen.

**Frontplatte eines Gehäuses.** Im eingebauten Zustand liegt rechts auf der elfenbeinfarbenen Platte ein blaues Rechteck. Die Platte allein ist gleichmäßig elfenbeinfarben. Auch beim gezielten Ausblenden der blauen Innenhalterung verschwindet das Rechteck, während Riegel und Gehäuse sichtbar bleiben. Im Schnitt durch die quaderförmigen Teile stand die Halterung 3 cm über die Vorderfläche hinaus. Um 14 cm nach innen versetzt, hat sie 3 cm Abstand zur Plattenrückseite. Die korrigierte Baugruppe zeigt an derselben Stelle unter gleichem Licht eine durchgehend elfenbeinfarbene Fläche.

[Eingebaut](examples/engine-check/before.png) · [Frontplatte allein](examples/engine-check/faceplate.png) · [Halterung ausgeblendet](examples/engine-check/isolated.png) · [Korrigierter Einbau](examples/engine-check/after.png) · [Gemessener Abstand](examples/engine-check/inspection.json) · [Pixelvergleich](examples/engine-check/isolation.json)

Eine Änderung der vorgegebenen Position vor dem Verschieben freigeben lassen. Den geforderten Freiraum in der korrigierten Szene nachmessen. Bei einem Gehweg den betroffenen Abschnitt über die erforderliche Breite und Höhe prüfen und die engste Stelle oder ein Hindernis mit Bezug zur Vorgabe festhalten.

## Unabhängiger Bildvergleich

Eine Vorlage, mindestens zwei Kandidaten und dieselben Kriterien für jeden Prüfer in einer JSON-Datei registrieren. Bildpfade beziehen sich auf diese Datei.

```json
{"reference":"Museum.png","candidates":{"Stand 1":"A.png","Korrektur":"B.png"},"reviewers":["A","B"],"criteria":["Ohrkontur","Halsmaterial"]}
```

```powershell
python "$skill/scripts/abnahme.py" blind vergleich.json runde
python "$skill/scripts/abnahme.py" auswerten runde bericht.json
python "$skill/scripts/abnahme.py" bildfolge bilder fundstellen.json --schnitt 0025.png
python "$skill/scripts/abnahme.py" bildfolge film.mp4 alle-frames.json --schnitt 00000025.png
```

Jedem Prüfer ausschließlich seinen eigenen Unterordner P01, P02 usw. geben. Zuordnung und Fremdurteile bis zur Auswertung getrennt halten. Die PNG-Kopien haben neutrale Zufallsnamen und entfernte Dateimetadaten. Die Prüfer tragen je Kriterium in `urteil.json` den bevorzugten Code ohne Dateiendung, `gleichwertig` oder `unentscheidbar` ein. Als Beleg eine sichtbare Stelle oder Bildnummer angeben. Die Prüfer dürfen auch bei gleicher Präferenz unterschiedliche Mängel feststellen.

* **Gering** bezeichnet eine örtlich begrenzte Auffälligkeit ohne wesentliche Wirkung auf das betrachtete Merkmal.
* **Erheblich** bezeichnet eine klar erkennbare Form-, Gestaltungs- oder Bewegungsabweichung.
* **Kritisch** bezeichnet einen Funktionsausfall oder Bildverlust. Besteht am bevorzugten Kandidaten ein abnahmeverhindernder Befund, setzt der Prüfer `blocks_preferred` auf `true`.

Die Auswertung prüft Bildprüfsummen, Kriterien und die abgegebenen Belege. Erheblicher oder kritischer Widerspruch sowie ein ausdrücklich blockierender Befund setzen `stop` auf `true`. Die Ausgabe enthält jedes Einzelurteil. Für die Nachprüfung einer Korrektur Ausgangs- und Korrekturstand gemeinsam neu anonymisieren. Bildfolgen lassen sich für den Parallelvergleich als identisch getaktete, nummerierte Kontaktbögen vorlegen. Für die wahrgenommene Geschwindigkeit ist zusätzlich die Wiedergabe bei der Zielbildrate erforderlich.

Die Prüfbilder berücksichtigen EXIF-Ausrichtung und Transparenz. Halbtransparente Pixel erscheinen auf neutralem Grau (128/255). Ist der spätere Hintergrund Teil des Kriteriums, vorher auf diesen Hintergrund montieren. Die private Zuordnung und der Abschlussbericht enthalten die SHA-256-Prüfsummen der eingelesenen Originaldateien.

### Automatische Abnahme einzelner Fassungen

`bildregie.py panel` startet die Prüfer lokal und akzeptiert auch einen einzelnen Kandidaten. Ein Manifest mit einem Ausschnitt auf der Sitzfläche kann so aussehen:

```json
{
  "reference":"vorlage.png",
  "candidates":{"Hocker":"hocker.png"},
  "reviewers":["Detailprüfung","Formprüfung"],
  "criteria":["Die Sitzfläche zeigt eine sichtbare Gitterstruktur."],
  "panelregeln":{
    "Die Sitzfläche zeigt eine sichtbare Gitterstruktur.":{
      "minimum":3,"region":[0.40,0.44,0.23,0.12]
    }
  }
}
```

```powershell
python "$skill/scripts/bildregie.py" panel pruefplan.json pruefrunde --verbindlich
```

`region` gibt links, oben, Breite und Höhe als Anteile der jeweiligen Bildbreite und Bildhöhe ab links oben an. Das Werkzeug rundet die vier Kanten auf ganze Pixel. Rechte und untere Kante sind ausgeschlossen. Bei anders gerahmter Vorlage lässt sich der Referenzausschnitt mit `region_vorlage` getrennt festlegen. Ohne Ausschnitte prüft das Werkzeug die ganze Ansicht. Die Prüfer erhalten je Kriterium ihre eigene Beschreibung des Referenzausschnitts und bewerten die sichtbaren Kandidatenausschnitte einzeln. Die tatsächlich gezeigten Ausschnitte bleiben in den Prüfordnern. [Ausschnitt für Auftrag und Bildvergleich umrechnen](produktionsrunde.md)

Der Mindestwert für ein Kriterium beträgt standardmäßig 3 (deutlich). Je nach Bildziel sind auch 2 (teilweise) und 1 (schwach) zulässig. Jede Rolle muss den festgelegten Mindestwert erreichen. Beurteilen alle Rollen das Merkmal als zu schwach, steht beim Kandidaten `verfehlt`. Uneinigkeit über das Erreichen der Schwelle oder eine unklare Antwort führt beim Kriterium zu `Nachprüfung`. Unter `kandidaten` stehen die einzelnen Pflichtkriterien und das Gesamturteil je Fassung. Die vergleichende Präferenz steht separat in `criteria`. Ein Sieger kann seine Pflichtkriterien verfehlen.

`--verbindlich` liefert bei einer blockierten Entscheidung oder wenn keine Fassung alle Kriterien erfüllt den Exitcode 2 und behält den Bericht. Bei mindestens einer geeigneten Fassung und unstrittiger Entscheidung ist der Exitcode 0. Die Prüfer nutzen dasselbe Bildmodell und können denselben Motiv- oder Zuordnungsfehler teilen. Für messbare Vorgaben stehen der [regionale Pixelvergleich](bildkritik.md) und die [freien Messregeln](passform-engine.md) zur Verfügung.

Der Bildfolgenscan arbeitet in lexikalischer Dateireihenfolge, zum Beispiel 0001.png, 0002.png. Bei einer Filmdatei decodiert FFmpeg jedes Bild der ersten Videospur. Der Scan vergleicht auf 128 × 128 skalierte Helligkeitsproben. Er markiert unveränderte, nahezu schwarze oder weiße Bilder, deutlichen Kantenverlust sowie ungewöhnlich große Helligkeits- und Bildsprünge. Geplante Schnitte mit `--schnitt` und dem ersten Bild der neuen Einstellung angeben. Die Meldungen sind Fundstellen zur Prüfung. Ein bewusst stehendes Motiv kann dieselben Messwerte wie ein eingefrorenes Bild liefern.

Filmische Schnitt- und Bewegungsprüfung, Prüfung von CGI-Indizien mit positivem Ersatzmerkmal, Rollen-Kalibrierung und Vergleich mehrerer Korrekturrunden sind im [Ablauf zur Filmkritik und Folgeprüfung](kritikrunden.md) beschrieben.

## Form und mehrere Fotovorlagen

```powershell
python "$skill/scripts/abnahme.py" rundblick figur.blend "Figur" rundum --anzahl 8
python "$skill/scripts/abnahme.py" ansichten register.json bericht.json
```

Der Rundblick isoliert die gewählte Sammlung und rendert gleichmäßig verteilte horizontale Blickrichtungen mit einer leichten Aufsicht. Die Geometrie wird anhand der ausgewerteten Vertices eingerahmt. Jede Richtung erhält ein Einzelbild und einen beschrifteten Platz auf dem Kontaktbogen. Bei fehlendem Licht zuerst eine Sichtbeleuchtung in der Quelldatei einrichten.

```json
{"required":["Front","Profil","Rückseite"],"views":[{"name":"Front","photo":"front.jpg","render":"front/modell.png","camera":"front/kamera.json","maximum_rms_px":10,"observations":["Kontur am Hals sichtbar."]}],"conflicts":["Die Rückseite ist auf den vorhandenen Fotos verdeckt."]}
```

Für jede Aufnahme Bildausschnitt und Pixelmaß festlegen, die in der Filmwerkstatt beschriebene Fotokamera mit getrennten Pass- und Kontrollpunkten anpassen und ihr `kamera.json` zuordnen. Ohne Kameradatei wird die Aufnahme als Sichtvergleich geführt. Fehlende Richtungen, Brennweite an der Suchgrenze, RMS-Abstand und der größte Kontrollpunktfehler bleiben im Bericht sichtbar. Die Pixelgrenze gilt für die festgelegte Bildauflösung. Der Fehler enthält Anteile aus Modellform, Kameralage und manueller Markierung. Eine bestandene Projektion misst keine verdeckte Tiefe.

Die Ansichtsauswertung kontrolliert bei aktuellen Kameradateien zusätzlich die SHA-256-Prüfsummen von Vorlage und erzeugtem Renderbild. Gleichnamige Ersatzbilder werden abgewiesen. Ältere Kameraergebnisse bleiben lesbar. Ihr Eintrag `kameranachweis` zeigt pro Datei, ob die zugehörige Prüfsumme vorliegt. `all_required_camera_sources_verified` zeigt, ob alle erforderlichen Ansichten an genau diese Bilddateien gebunden sind.

`ansichten --verbindlich` gibt bei fehlender Pflichtansicht, unbelegter Zuordnung, überschrittener RMS- oder gespeicherter Kamerakontrollgrenze sowie offenen Widersprüchen im Register Exitcode 2 aus. Der Messbericht bleibt erhalten. Bei einem Widerspruch zwischen einem vorhandenen Hash und der Datei bricht die Auswertung bereits vor dem Erstellen des Berichts ab.

## Kleidung, Mechanik, Requisiten und Spielbudget

```powershell
python "$skill/scripts/abnahme.py" muster beispiel
python "$skill/scripts/abnahme.py" modell beispiel/pruefmuster.blend beispiel/rezept.json ergebnis.json
```

Das erzeugte Beispiel enthält zwei modellierte, gefaltete Stofflagen mit offenen Säumen und Taillen, drei Posen, eine zweigeteilte gefaste Baugruppe mit Klappe und ein vereinfachtes Handmodell mit Messstab. Die editierbare Rezeptdatei ist zugleich eine vollständige Vorlage für eigene Assets.

* `assets` wählt Sammlungen. Der Test summiert ausgewertete Netze, Kurven, Schrift und Oberflächen jeweils einmal. `budget` gibt maximale Dreiecke, Mindestzahl der UV-Lagen sowie zulässige Dreiecke mit fehlender oder flächenloser aktiver UV-Abwicklung vor. Die Zahlen gelten für den Auswertungsstand des Viewports in den gewählten Frames.
* `collisions` prüft Oberflächenschnitte. Bei `closed_obstacle` misst es den vorzeichenbehafteten Vertexabstand und den kleinsten Abstand zwischen den Dreiecksflächen einschließlich ihrer Kanten. `min_clearance` gilt in Blender-Szeneneinheiten für jede gewählte Pose. Das Hindernis muss geschlossen und nach außen orientiert sein.
* `stacks` prüft Modifikatortypen in Auswertungsreihenfolge, flächenlose Dreiecke und optional Gerichtetsein und Geschlossenheit der ausgewerteten Geometrie. `segments` prüft freie Öffnungen, Fugen sowie belegte Gegenproben an tatsächlichen Netzflächen.
* `alignments` prüft Distanz und Achsenwinkel an mitgeführten Objekt- oder Empty-Ursprüngen. Die Befestigungspunkte müssen sich an den physischen Griff- oder Lagerstellen befinden. Die zulässigen Grenzen definiert das Rezept.

Bei einer Grenzwertverletzung bleibt das JSON mit den Messwerten erhalten und der Prozess endet mit Fehlerstatus. Der Test bewertet statische oder animierte Kleidungsgeometrie in den angegebenen Posen. Eine dynamische Simulation zwischen zwei Messzeitpunkten erfordert zusätzliche Laufzeitmessungen.
