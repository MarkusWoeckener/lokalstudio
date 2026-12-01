# KV62 und Sahure · Keramik, Metalle, Einlagen, Fassungen und Beläge

Die Schlüssel entsprechen den Dateinamen in `templates/materialien`. Alle nativen Materialien enthalten ihre Texturen. UVs in der angegebenen Breite je Kachelung anlegen. Die drei portablen PNGs pro Material enthalten Farbe (sRGB), ORM (Rot = Umgebungsverdeckung, Grün = Rauheit, Blau = Metallanteil) und Tangentennormale mit positiver Y-Achse. Fundort und Objekt bestimmen die Zuweisung. Farbtöne, Korngrößen, Einschlüsse und Abrieb sind anschauliche Annäherungen.

Die Fundnummern und Kartenbezeichnungen folgen Howard Carters Dokumentation im Griffith Institute, Oxford.

## Gebrauchs- und Siegelton

- **siegelton** (50 mm). Ungebrannter, getrockneter Ton für Verschlüsse. Gruppe 36e und 68c, Halbfragment bei Behälter 37 in Carter-Karte 37/2. Stempelbild, Abdruck der Schnur und Bruch werden für ein identifiziertes Siegel am Objekt modelliert.
- **gefaesston** und **rotpolitur** (72 mm). Unglasierter matter Gefäßscherben und eine rot polierte Oberfläche mit lokal verdichteten Zügen. Roter Becher 15a, Keramik aus Gruppe 32 und ausdrücklich polierter roter Schalenrand in Carter-Karte 40/3. Für bemalte Gefäße 23/24 die belegten Motive als abgrenzbare Farbschicht über dem Scherben aufbauen.

## Metall und Oberflächenzustände

- **goldblech** (90 mm). Getriebenes Gold am Thron 91 und dickes Goldblech an Fragment 43q(4). Carter-Karte 91/01. Blechränder, Überlappung und getriebene Figuren brauchen die Objektgeometrie.
- **goldbronze** (60 mm). Deckendes Gold auf Bronze und kleine Freilegungen. Stifte 122rrrr. Für eingelegtes Gold wie an der Bronzeschlange 54b die Materialgrenzen nach Vorlage am Mesh oder mit der Objektmaske setzen. Für flächig vergoldetes Holz dient weiterhin Blattgold.
- **massivgold** und **goldgranulation** (55 und 50 mm). Polierte, massive Goldteile etwa Schnalle 50tt(1); granulierte Arbeit am Griff 98. Der kachelbare Granulationsausschnitt dient als Relief. In äußerster Nähe können die einzelnen Körner auf der Silhouette Geometrie benötigen.
- **silberkorrosion** (50 mm). Dunkle Korrosionsschicht mit Resten metallischer Reflexe. Für die korrodierten Silberkrallen des Schakals 261. Für schwach angelaufene Silberstücke existiert weiterhin der Schlüssel `silber`.

## Gläser, Glasur und Kalzit

- **indigoglas**, **rotglas**, **tuerkisglas**, **weissglas** (45 mm). Sattes Indigo an 32k und 32l, Rot am Amulett 46y, transluzentes Weiß an 32j sowie farbige Kanopenschrein-Einlagen. Bei dunklen Einlagen Lichtdicke und Hinterlegung passend zur Vorlage wählen. Für Brechung einen geschlossenen Körper verwenden.
- **fayencehellblau** und **fayencedunkelblau** (55 mm). Helle und dunkle Glasuren über körnigem Untergrund. Farbklassen ausdrücklich in Carter-Karte 90/1 und Carter-Karte 91/07. Die bestehende grünblaue Fayence ergänzt beide.
- **faserkalzit** (55 mm). Durchscheinender, längsfaseriger Stein am Thron. Carter-Karte 91/07 nennt „fibrous calcite transparent stone“. Die Fasern auf der Einlage in die richtige Richtung legen. Die native Fassung unterstützt Lichtstreuung. Der Katalog enthält zusätzlich massiven, wolkigen Alabaster.

## Farbfassungen und datierte Überzüge

- **pigmentblau**, **pigmentgruen**, **pigmentrot**, **pigmentgelb**, **pigmentweiss**, **pigmentschwarz** (180 mm). Verwandte matte Farbaufträge mit den getrennten Aktualisierungen für Farb- und Kornwirkung. Die Vorlagen geben Farbklassen an. Konkrete Pigmentchemie ist am jeweiligen Objekt zu belegen. Sahure (Sternendecke Blau/Gelb und rote Vorzeichnung). KV62: Carter-Karte 21/01 zu mehrfarbiger Bemalung, einschließlich der Unsicherheit zwischen gealtertem Blau und Schwarz; Carter-Karte 80 zum weißen Anstrich. Objektbezogene Figuren, Linien und Bildregister als eigene Masken anlegen.
- **konservierungswachs** (90 mm). Konservatorischer Paraffinüberzug auf einer farbigen Fassung. Der native Knoten „Farbe der Fassung unter dem Film“ nimmt die individuelle Grundfarbe auf. Davies beschreibt die Farbveränderungen der Truhe 21 in Carter-Karte 21/01, Carter dokumentiert die Anwendung in Carter-Karte 21/4. Diese Variante gehört zur entsprechend datierten Ansicht nach der Grabungsbehandlung.

## Harze, organische Rückstände und Flüssigkeit

- **rotharz** und **dunkelharz** (45 mm). Kompakte polierbare Harzkörper, etwa rote Fragmente 43q(6), Harzperlen der Vorkammer und eine dunkle Perle 43q(2) mit fraglicher Materialbestimmung. Bei Ring 54gg ist die Wahl zwischen Harz und Bernstein laut Register offen. Die Arbeitsfarbe trifft keine neue Bestimmung. Der schwarze Überzug geschnitzter Objekte hat seinen eigenen Schlüssel `schwarzharz`.
- **raeucherwerk** (45 mm). Modellfarbe und körnige Oberfläche für die vier Räucherkugeln 32t. Pflanzliche Zusammensetzung und genaue Färbung sind offen.
- **gefaessrueckstand** (55 mm). Dunkler trockener Bodensatz für Gefäß 20. das Aussehen beschreibt einen Rückstand, seine stoffliche Bestimmung ist offen.
- **lampenoel** (60 mm). Öloberfläche für die im KV62-Präsentationsmodell eingesetzten Lampen. Für die native Transmission ein dünnes geschlossenes Volumen mit einem modellierten Meniskus am Rand verwenden. Die Bühnenbeleuchtung des begehbaren Projekts beruht auf einer gestalterischen Entscheidung.
