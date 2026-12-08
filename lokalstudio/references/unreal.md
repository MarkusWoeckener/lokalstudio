# Einen Film direkt in Unreal rendern

[PowerShell im Projektordner vorbereiten](../SKILL.md#set-up-the-specialist-examples).

Für eine bestehende Unreal-Szene liefert die Movie Render Queue (MRQ) Einzelbilder in der Bildgröße und Bildrate des Presets bzw. der Level Sequence. Die hier geprüfte Installation ist Unreal Engine 5.8.4 für Windows. Die Engine läuft lokal und unterliegt der Epic-Lizenz.

## Film ohne vorhandenes Projekt erzeugen

Der Beispielbefehl baut eine neue Map mit Licht, Kamera und animiertem Würfel, eine einsekündige Level Sequence und ein PNG-Preset. Er erzeugt 24 Bilder bei 320 × 180 Pixeln. Mit dem optionalen FFmpeg-Pfad entsteht außerdem `clip.mp4`. Das Projekt bleibt als editierbare `.uproject` mit seinen Assets im gewählten Ordner. Der Zielordner muss neu sein.

```powershell
python "$skill/scripts/unreal_example.py" `
  --editor (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source `
  --directory "arbeit/Mein neuer Testfilm" `
  --ffmpeg (Get-Command ffmpeg -ErrorAction Stop).Source
```

## Auftrag vorbereiten

- Verwende die zum Projekt passende Engine und eine gespeicherte Map. In der Level Sequence muss eine Camera Cuts-Spur mindestens den gewünschten Bereich abdecken. Bindet sie eine Kamera aus der Map, müssen diese Map und diese Sequenz zusammengehören.
- Für den hier verwendeten Weg benötigt das Projekt das Plugin **Movie Render Queue** und ein gespeichertes **Movie Pipeline Primary Config**-Asset. Wähle im Preset einen Bildausgabepass (z. B. Deferred Rendering), PNG oder EXR, Bildgröße und ein neues Ausgabeverzeichnis. Unreal speichert Auflösung und Zielordner im Preset. Die Projekterweiterung für Python ist nur nötig, wenn ein Skript die Assets erstellen soll.
- Übergib bei der Map den Paketpfad, bei Sequenz und Preset den Objektpfad. Beispiel: `/Game/Film/Set`, `/Game/Film/Clip.Clip` und `/Game/Film/PNG.PNG`. Der Launcher akzeptiert vorhandene Projekte und Assets. Kläre vor Änderungen an einem bestehenden Projekt den vorgesehenen Arbeitsstand.

## Rendern

Ersetze Projekt, Assetpfade und Logdatei durch die tatsächlichen Werte.

```powershell
python "$skill/scripts/unreal_render.py" `
  --editor (Get-Command UnrealEditor-Cmd -ErrorAction Stop).Source `
  --project "arbeit/MeinFilm.uproject" `
  --map /Game/Film/Set `
  --sequence /Game/Film/Clip.Clip `
  --preset /Game/Film/PNG.PNG `
  --log "arbeit/Ausgaben/Runde-01/render.log"
```

Der Launcher erzeugt für den Prozess einen eigenen Windows-Desktop, wechselt nie dorthin und setzt `-RenderOffscreen`. Der Renderer benötigt eine funktionierende Grafikschnittstelle. `-nullrhi` eignet sich für ein Commandlet zum Erstellen von Assets, nicht für die Bildausgabe. Verweigert Windows das Erstellen des privaten Desktops, endet der Launcher vor dem Engine-Start.

Prüfe die tatsächliche Anzahl, Pixelmaße und Bildinhalte der PNGs oder EXRs. Vergleiche bei einer bewegten Einstellung Anfang und Ende. Schwarze Bilder können etwa durch eine falsche Kamerabindung oder fehlendes Licht entstehen. Verwende für die anschließende Filmkodierung die Bildrate der Sequenz. Bei Ton gehört die zugehörige lokale WAV-Datei später in den Schnitt.

**Lokal geprüft am 28. November 2026.** Der Beispielbefehl erzeugte mit Unreal 5.8.4 und Movie Render Queue auf diesem PC die gespeicherte Map, die Sequenz, das Preset und alle 24 PNGs. Die anschließend mit FFmpeg kodierte H.264-Datei ließ sich vollständig dekodieren. Alle 24 Bilder hatten 320 × 180 Pixel und unterschieden sich voneinander. Die Einzelbildprüfung zeigte den beleuchteten Würfel.

[Epic-Dokumentation zur Movie Render Queue per Kommandozeile](https://dev.epicgames.com/documentation/en-us/unreal-engine/using-command-line-rendering-with-move-render-queue-in-unreal-engine?application_version=5.8) · [Microsoft-Dokumentation zu isolierten Windows-Desktops](https://learn.microsoft.com/en-us/windows/win32/winstation/desktops)
