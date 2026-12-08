# Filmkritik, CGI-Indizien und Korrekturrunden

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Film durch Schnitt- und Bewegungsprüfer sichten

Im normalen Blindmanifest wählt `filmframes` zwei bis acht aufsteigende Frameindizes ab null. Alle Fassungen und die Vorlage müssen diese Frames enthalten. Der lokale Bildprüfer sieht eine Tafel in Leserichtung mit den tatsächlichen Präsentationszeiten jeder Fassung. Er liest Änderungen im gewählten Ausschnitt und kann die sichtbare Abfolge beschreiben. Die Wahrnehmung flüssiger Bewegung bei Abspielgeschwindigkeit braucht eine eigene Sichtung.

~~~json
{"reference":"vorlage.mp4","candidates":{"Entwurf":"film.mp4"},"filmframes":[0,2,5,7],
 "criteria":["Die Szene beginnt sichtbar und endet schwarz."],
 "panelregeln":{"Die Szene beginnt sichtbar und endet schwarz.":{"minimum":3,"schweregrad":"kritisch",
    "filmgrenzen":[{"frame":0,"merkmal":"grauwert","bereich":[15,220]},
                   {"frame":7,"merkmal":"grauwert","bereich":[0,2]}]}}}
~~~

~~~powershell
python "$skill/scripts/bildregie.py" panel filmplan.json arbeit/filmkritik --verbindlich
~~~

Für Filme starten standardmäßig `film-editor` und `motion`, für Einzelbilder `art-director` und `realism`. Eine eigene `reviewers`-Liste bleibt möglich. Über `rollenprofile` lässt sich einem benannten Prüfer eine konkrete Aufgabe zuordnen, etwa `{"Detailkontrolle":"verifier"}`. Weitere Profile sind `detail` und `verifier`. Ein Verifier überprüft nur den vereinbarten sichtbaren Befund. Jede Rolle nutzt einen eigenen Modellprozess. Frei gewählte Prüfernamen funktionieren weiterhin.

Mit `filmregion` wählt man für alle Bilder denselben normierten Ausschnitt aus x, y, Breite, Höhe. Je gezeigtem Frame verzeichnet der Bericht den mittleren Grauwert und die mittlere absolute RGB-Änderung zum vorigen gezeigten Frame auf einer Skala von 0 bis 255. Die Messungen verwenden den verkleinerten Prüfausschnitt vor dem Beschriften. Eine verfehlte `filmgrenze` setzt den Kriterienwert auf null und hält die Messabweichung im Beleg fest. Der erste Frame besitzt keine vorhergehende RGB-Messung.

Wenn die Zahlen ein Kriterium vollständig definieren, kann in dessen Regel zusätzlich `"filmwertung":"messung"` stehen. Dann muss auch die Vorlage die angegebenen Grenzen erfüllen. Das Werkzeug wendet den Messentscheid auf jeden Kandidaten an und kennzeichnet ihn in `reine_messkriterien`. Die Wiederholung derselben objektiven Messung in beiden Prüfbögen zählt als ein Messbeleg. Eine rein gemessene Runde enthält keine Bildmodellurteile.

## Ein CGI-Indiz und seinen Ersatz im gesamten Film prüfen

~~~powershell
python "$skill/scripts/cgipruefung.py" materialfilm.mkv merkmale.json arbeit/filmcheck --breite 640 --verbindlich
~~~

Ein Beispiel prüft, ob sich ein kontrastreiches Muster alle acht Pixel exakt wiederholt und ob stattdessen lokale Variation sichtbar wird.

~~~json
{"regeln":[{"name":"Wiederholte Texturkachel und sichtbare Variation","region":[0,0,1,1],
 "indiz":{"messungen":[{"merkmal":"periodenabweichung","versatz_px":[8,0],"bereich":[0,1]},
                       {"merkmal":"kontrast","bereich":[10,125]}]},
 "ersatz":{"messungen":[{"merkmal":"periodenabweichung","versatz_px":[8,0],"bereich":[10,255]},
                        {"merkmal":"kontrast","bereich":[10,125]}]}}]}
~~~

Der Befehl akzeptiert auch ein einzelnes Foto oder Renderbild. Er untersucht **jeden dekodierten Frame**. Ein CGI-Indiz ist ein zu untersuchender Hinweis für die gewählte Gestaltungsabsicht. Repetitionen können etwa bei einem Gitter erwünscht sein. Die Projektvorgaben legen fest, welche Merkmale vorliegen sollen. Ein technisch entferntes Indiz und ein weiterhin fehlender Ersatz erhalten getrennte Befunde. Aufeinanderfolgende Treffer desselben Typs werden mit erstem und letztem Frame und deren Zeitmarken zusammengefasst.

Pro Indiz und Ersatz entweder eine Ja-/Nein-Frage in `frage` oder eine gemeinsam einzuhaltende Liste `messungen` angeben. Sichtfragen wie „Sind einzelne versetzte Flechtstränge im Sitzfeld erkennbar?“ brauchen das lokale Bildmodell. Unklare Modellantworten führen zur Nachprüfung. Bei vielen verschiedenen Frames können Sichtfragen deutlich länger dauern als Pixelmessungen. Eine bereits im selben Lauf beantwortete Frage darf bei exakt identischen sichtbaren Ausschnittspixeln wiederverwendet werden.

Die möglichen Messgrößen sind Helligkeitsmittel `helligkeit`, Helligkeitsstreuung `kontrast`, mittlere Differenz benachbarter Helligkeitspixel `kantenmittel` sowie `periodenabweichung` als mittlere absolute Grauwertdifferenz im Überlappungsbereich bei vorgegebenem Pixelversatz. Für diese Größen gilt die 8-Bit-Skala. `hellclip_anteil` und `dunkelclip_anteil` zählen Anteile von 0 bis 1 für Grauwerte ab 250 oder bis 5. Die maximale Analysebreite und das Seitenverhältnis bestimmen die Pixelgröße. Der Bericht enthält die tatsächliche Bildgröße und ausschnittsbezogene Einzelbefunde. Bei einem Trefferfenster bzw. einer offenen Sichtfrage liefert `--verbindlich` Exitcode 2.

## Wie der nächste Prüfschritt entsteht

~~~powershell
python "$skill/scripts/kritikfolge.py" folge.json arbeit/korrektur.json --verbindlich
~~~

~~~json
{"runden":[{"bericht":"runde1/befund.json","kandidat":"Grobmodell"},
           {"bericht":"runde2/befund.json","kandidat":"Neufassung"}],
 "kalibrierung":[
    {"bericht":"kontrollen/befund.json","kandidat":"Sichtbares Gitter","soll":{"Sitzgitter erkennbar":"erfüllt"}},
    {"bericht":"kontrollen/befund.json","kandidat":"Glatte Platte","soll":{"Sitzgitter erkennbar":"verfehlt"}}],
 "obergrenzen":{"Sitzgitter erkennbar":1},"aenderungstoleranz":0}
~~~

Die Folge verwendet zuvor erzeugte absolute Panelurteile. Für den Rundenvergleich müssen Vorlage, Kriterien, Mindestwerte, Modell, Prüfrollen und Ausschnitte zusammenpassen. Der Bericht nennt geänderte Einzelbefunde und die nächste Korrektur. Verfehlte Merkmale werden nach vereinbartem Schweregrad und dann nach Punkteabstand zur Vorgabe geordnet. Optional begrenzt eine verfehlte Anforderung die zusammengefasste Bewertung auf der lokalen Skala von 0 bis 3. Bei Unklarheit bleibt die Gesamtpunktzahl offen. Ein hoher Mittelwert kann keine fehlgeschlagene Pflichtprüfung aufheben.

Für die optionale Kalibrierung vor der Bewertung festlegen, welche Merkmale der unabhängigen Kontrollproben sichtbar bzw. fehlend sein müssen. Die Kalibrierung prüft die Bewertung jeder Rolle gegen ein Positiv- und Negativbeispiel je Kriterium. Im Bericht bleiben fehlende Gegenproben und falsche Urteile sichtbar. Die Rundenentscheidung verlangt in diesem Fall eine Nachprüfung der Kalibrierung.

Bei zwei verschiedenen Fassungen mit denselben offenen Befunden und ohne Änderung einer Rollenwertung über die angegebene Toleranz meldet das Werkzeug „Kein belegter Fortschritt“. Es trennt diese Situation von der erneuten Prüfung identischer Dateidaten und von widersprüchlichen Rollenurteilen. Die Entscheidung „Pflichtmerkmale erfüllt“ bezieht sich auf die angegebenen Bildkriterien. Historische Zuordnung und gestalterische Freigabe trifft der Bearbeiter.
