# Produktionsauftrag und belegte Runden

Die Aufnahme schlägt anhand von Bildziel, Eingabedatei und Referenz zwei bis vier lokale Einstiege vor. Eine explizite Produktwahl hat Vorrang. Ohne Eingaben beginnt sie mit einem editierbaren Filmbriefing. `--bestand` akzeptiert eine existierende lokale Datei. `--referenz` ist wiederholbar. Lokale Referenzdateien erhalten beim Journalstart eine Prüfsumme. Webadressen werden als Quellenverweise festgehalten. Für einen Bildvergleich wird die tatsächliche Bilddatei benötigt.

~~~text
python scripts/filmjournal.py arbeit/film.db aufnahme arbeit/aufnahme --ziel "Vorhandene Szene als Film zeigen" --bestand zimmer.blend
python scripts/filmjournal.py arbeit/film.db start --auftrag arbeit/aufnahme/auftrag.json
python scripts/filmjournal.py arbeit/film.db fortschritt
~~~

Vor dem Start `auftrag.json` für das Motiv bearbeiten. `produkt` kann blenderfilm, webfilm, modell, unreal, unity oder webansicht sein. Ein höheres `risiko` priorisiert die erste Probe und die Auswahl noch offener Einstellungen. Für einen belegten Vergleich an jeder Einstellung die sichtbare Prüffrage, die Messregion und passende Grenzen festlegen. Die Messwerte gelten für die EXIF-ausgerichteten, über neutralem Grau dargestellten Bildpixel. Ohne Region gilt das ganze Bild.

~~~json
{
  "produkt":"blenderfilm", "ziel":"Lesbare Kanten am Sockel", "look":"Streiflicht",
  "referenzen":[], "rundenbudget":4, "qualitaet":{"engine":"CYCLES","skala":50},
  "shots":[{"id":"kante","risiko":3,"frage":"Zeigt die Nahaufnahme die Sockelkante?",
            "region":[10,10,80,65],"grenzen":{"kontrast":[10,110],"kantendichte":[0.02,0.9]}}]
}
~~~

Die Region ist das Rechteck von x0,y0 bis ausschließlich x1,y1. Für jede eingesetzte Größe gibt das Wertepaar Minimum und Maximum an. Helligkeit und Kontrast sind Mittelwert und Standardabweichung des Graubilds von 0 bis 255. Die Schärfekennzahl ist die Varianz des diskreten Laplace-Filters im Bildinneren. Kantendichte ist der Anteil innerer Pixel mit einem zentralen Helligkeitsgradienten von mindestens 16 Graustufen pro Pixel. Rauschen, Materialstruktur und Auflösung beeinflussen diese Zahlen. Für verbindliche Grenzwerte eine akzeptierte Vorlage und eine bewusst verschlechterte Variante in derselben Auflösung messen. Das Journal beantwortet die festgelegten messbaren Kriterien. Für die sichtbare Bedeutung eines Details das Bildpanel oder die Fotoprüfung einsetzen.

~~~text
python scripts/studio.py render zimmer.blend arbeit/bilder --start 1 --end 2 --scale 50
python scripts/filmjournal.py arbeit/film.db probe kante arbeit/bilder/frame-000001.png --renderbericht arbeit/bilder/frames.json
python scripts/filmjournal.py arbeit/film.db regienotiz --shot kante "Die Fuge unter der Sitzkante besser trennen."
python scripts/filmjournal.py arbeit/film.db fortschritt
~~~

Das Journal behält erfolgreiche Bilder samt Prüfsumme und den Wortlaut der Regienotiz. Die Zahl unter `offene_regie` ist die Notiznummer. Nach der fachlichen Sichtung den Beleg mit `probe .. --erledigt NUMMER` verknüpfen. Eine verfehlte Probe schließt eine Notiz nicht. Die Ergebnisse des Renderberichts sind über den Bildhash gebunden. Vergleichbar sind Engine, Auflösung in Pixeln, Skalierung, Cycles-Samples, Farbansicht, Look, Belichtung und Gamma. Alte Renderberichte bleiben für ihre bisherigen Aufrufe verwendbar. Für neue verbindliche Qualitätsvorgaben ein Bild mit der aktuellen Version rendern.

Mehrere erzeugte Varianten lassen sich ohne Desktop-Eingriff abnehmen. Eine JSON-Liste enthält etwa `[{"shot":"kante","bild":"variante1.png"},{"shot":"kante","bild":"render/frame-000001.png","renderbericht":"render/frames.json","erledigt":[3]}]`. `filmjournal.py arbeit/film.db probenliste varianten.json` wählt aus den angegebenen Kandidaten die nächste offene Einstellung. Die Liste endet, sobald der Auftrag erfüllt ist, kein passender Kandidat mehr vorliegt oder das Rundenbudget verbraucht ist. `fortschritt` zeigt verbleibende Runden, nächste Einstellung, gültige Bildstände und offene Notizen. Exitcode 2 kennzeichnet einen offenen oder erschöpften Stand. Der bestehende freie Journalmodus über `start --ziel` und `runde` bleibt verfügbar.

Bei der Übergabe kontrolliert `filmjournal.py .. uebergabe FILM --datenschutz-geprueft` die gespeicherten Belegdateien, das deklarierte Bildziel und die Dateieigenschaften. Die persönliche Inhaltsprüfung umfasst etwa Gesichter, Schrifttafeln, vertrauliche Inhalte und fremde Rechte. Für einen Beitrag erzeugt das folgende Werkzeug eine lokale, vollständig dekodierte MP4, einen editierbaren Text und einen Prüfsummenbericht.

~~~text
python scripts/filmabgabe.py arbeit/film.mp4 arbeit/sozial --format 9:16 --breite 1080 --titel "Das Stufenprofil" --post "Die beleuchtete Kante im Detail."
~~~

Die Ausgabe passt den vollständigen Bildausschnitt mit Rand ein. Original-Metadaten und Kapitel werden verworfen. Der Entwurfstext wird auf E-Mail-Adressen und lokale Pfade geprüft. Bei `--repo` entsteht zusätzlich eine lokale Git-Arbeitskopie mit den drei zur Aufnahme vorgemerkten Abgabedateien. Für Rechtebeurteilung und Veröffentlichung entscheidet der Bearbeiter separat.
