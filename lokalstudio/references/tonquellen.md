# Aufnahmen suchen und Musik schneiden

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

## Freie Originalaufnahmen übernehmen

Die Suche fragt Wikimedia Commons ohne Konto nach Audiodateien. Sie liest Urheber und Lizenzangaben vom jeweiligen Datei-Eintrag. Treffer tragen eine explizite CC0-, CC-BY- oder CC-BY-SA-Lizenz aus den unterstützten Standardversionen und einen Urheber- oder Namensnennungseintrag. Die Lizenzfassung und ein permanenter Link auf den Datei-Eintrag stehen im Ergebnis. Eine Suchanfrage verwendet nur die angezeigten Katalogtreffer. Spezifische Namen oder Sprachvarianten können zusätzliche Aufnahmen liefern.

~~~powershell
python "$skill/scripts/tonatelier.py" quellensuche "bell" --anzahl 15
python "$skill/scripts/tonatelier.py" quelle-laden 131738450 arbeit/ton/glocke
python "$skill/scripts/tonatelier.py" suche arbeit/ton Winsen
~~~

Beim Import werden die Metadaten erneut abgerufen, Dateigröße und Original-Prüfsumme verglichen sowie das Original und eine 48-kHz-WAV für den Tonplan gespeichert. Der Ordner enthält die WAV-Prüfsumme und vollständigen Lizenzmetadaten in quelle.json, eine kopierbare Namensnennung in Credits.txt und eine CSV für den Lautheitsmaster. Die lokale Suche findet importierte Aufnahmen anhand von Titel, Urheber und Lizenz. Für Schnittprojekte den betreffenden Aufnahmeordner samt Quellenbeleg mitgeben. Bei einer Veröffentlichung die Namensnennung, die Änderungen und gegebenenfalls die Weitergabe unter gleicher Lizenz berücksichtigen. [Commons-Beispielaufnahme](https://commons.wikimedia.org/wiki/File:Klang_der_Glocke_des_Schlosses_Winsen.ogg) · [MediaWiki-Dateiinformationen](https://www.mediawiki.org/wiki/API:Imageinfo)

## Mehrere Abschnitte auf Taktgrenzen schneiden

~~~powershell
python "$skill/scripts/tonatelier.py" quelle-laden 32653203 arbeit/ton/schlagzeug
python "$skill/scripts/tonatelier.py" arrangement arbeit/ton/schlagzeug/aufnahme.wav arbeit/musik --takte 4:4 1:1 5:6
~~~

Die Bereiche sind inklusive und beginnen bei Takt 1. Angegeben wird ihre Reihenfolge im Film. Im Beispiel folgen auf Takt 4 der erste sowie der fünfte und sechste Takt. Das Werkzeug misst Anschläge und sucht zu jeder angeforderten Abschnittsgrenze einen passenden Anschlag. Das Dateiende darf eine auf das Taktgitter fallende Schlussgrenze bilden. Am Anfang und Ende jedes Abschnitts liegt standardmäßig eine 4-ms-Blende. Die Gesamtlänge und die Schnittpositionen bleiben dabei erhalten. arrangement.wav ist der neue Schnitt. schnitt.json enthält alle Quell- und Zielgrenzen in 48-kHz-Samples.

Voreingestellt ist Viervierteltakt mit dem ersten erkannten Schlag als Eins. Bei Auftakt oder Halb- und Doppeltempo die musikalische Zählung mit --eins in Sekunden, --schlaege und --bpm angeben. Beispiel für einen Dreivierteltakt mit Auftakt: --eins 0.5 --schlaege 3 --bpm 96. Eine fehlende Taktgrenze führt zu einem Fehler. Freies Rubato und Stücke mit deutlichen Tempowechseln brauchen abschnittsweise gesetzte Tempi oder manuelle Musikbearbeitung.

## Abgeschnittene Geräusche erkennen

Der bestehende Befehl mischen gibt für jede Überschreitung des Filmendes beim betroffenen Geräusch eine Warnung aus. spuren.json speichert Spur, Einsatz und die tatsächlich abgeschnittenen Sekunden und Samples in warnungen. Die produzierte Mischung behält die im Plan vorgegebene Dauer. Bei unbeabsichtigter Kürzung den Einsatz vorziehen, eine kürzere Aufnahme wählen oder die Filmdauer anpassen.
