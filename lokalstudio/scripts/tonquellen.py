"""Search and import freely licensed audio from Wikimedia Commons with its item-level provenance."""

import csv
from datetime import datetime, timezone
from hashlib import file_digest, sha1
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import urllib.parse
import urllib.request

from studio import ffmpeg


API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "Lokalstudio/1.0 (desktop audio production; Wikimedia Commons API)"
FIELDS = "url|mime|mediatype|size|sha1|extmetadata"


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pieces = []

    def handle_data(self, data):
        self.pieces.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"br", "p", "div", "li"}:
            self.pieces.append(" ")


def plain(value):
    parser = PlainText()
    parser.feed(value)
    return " ".join("".join(parser.pieces).split())


def public_license(url):
    address = urllib.parse.urlsplit(url)
    if address.scheme not in {"http", "https"} or address.hostname != "creativecommons.org":
        return None
    path = address.path.strip("/")
    match = re.fullmatch(
        r"(licenses/(by(?:-sa)?)/(1\.0|2\.0|2\.5|3\.0|4\.0)|publicdomain/zero/1\.0)(?:/deed(?:\.[a-zA-Z_-]+)?)?",
        path,
    )
    if not match:
        return None
    name = "CC0 1.0" if not match[2] else f"CC {match[2].upper()} {match[3]}"
    return name, f"https://creativecommons.org/{match[1]}/"


def request(url):
    return urllib.request.urlopen(
        urllib.request.Request(url, headers={"User-Agent": USER_AGENT}), timeout=30
    )


def query(**parameters):
    args = dict(
        action="query", format="json", formatversion=2, prop="info|imageinfo", iiprop=FIELDS, **parameters
    )
    with request(API + "?" + urllib.parse.urlencode(args)) as response:
        data = json.load(response)
    if "error" in data:
        raise ValueError(data["error"].get("info", str(data["error"])))
    return data.get("query", {}).get("pages", [])


def record(page):
    if page.get("ns") != 6 or not page.get("imageinfo"):
        return None
    file = page["imageinfo"][0]
    if file.get("mediatype") != "AUDIO" or Path(
        urllib.parse.urlsplit(file.get("url", "")).path
    ).suffix.lower() in {".midi", ".mid"}:
        return None
    metadata = file.get("extmetadata", {})
    rights = public_license(metadata.get("LicenseUrl", {}).get("value", ""))
    artist = plain(metadata.get("Artist", {}).get("value", ""))
    credit = plain(metadata.get("Attribution", {}).get("value", ""))
    if not rights or not (artist or credit):
        return None
    return dict(
        id=page["pageid"],
        titel=page["title"],
        urheber=artist,
        namensnennung=credit,
        lizenz=rights[0],
        lizenz_url=rights[1],
        quelle=file["descriptionurl"],
        nachweis=f"https://commons.wikimedia.org/w/index.php?oldid={page['lastrevid']}",
        datei_url=file["url"],
        bytes=file["size"],
        sha1=file["sha1"],
    )


def search(text, limit):
    if not 1 <= limit <= 30 or not text.strip():
        raise ValueError("Suchbegriff und Trefferzahl zwischen 1 und 30 angeben.")
    pages = query(
        generator="search",
        gsrnamespace=6,
        gsrlimit=min(50, max(12, limit * 2)),
        gsrsearch=text.strip() + " filetype:audio",
    )
    return [row for p in sorted(pages, key=lambda p: p.get("index", 0)) if (row := record(p))][:limit]


def download(page_id, dest):
    pages = query(pageids=page_id)
    row = record(pages[0]) if pages else None
    if row is None:
        raise ValueError(
            "Keine importierbare Commons-Audioaufnahme mit eindeutiger freier Lizenz und Urheberangabe."
        )
    url = urllib.parse.urlsplit(row["datei_url"])
    if url.scheme != "https" or url.hostname != "upload.wikimedia.org":
        raise ValueError("Unbekannte Mediendomain.")
    extension = Path(urllib.parse.unquote(url.path)).suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,8}", extension):
        raise ValueError("Unbekannte Dateiendung.")
    path = dest / ("original" + extension)
    fingerprint = sha1()
    with request(row["datei_url"]) as response, path.open("xb") as sink:
        while chunk := response.read(1024 * 1024):
            sink.write(chunk)
            fingerprint.update(chunk)
    if path.stat().st_size != row["bytes"] or fingerprint.hexdigest() != row["sha1"]:
        raise ValueError("Remote-Datei hat sich seit der Lizenzabfrage geändert; bitte erneut abrufen.")
    out = dest / "aufnahme.wav"
    subprocess.run(
        [
            ffmpeg(),
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:a:0",
            "-vn",
            "-map_metadata",
            "-1",
            "-ar",
            "48000",
            "-c:a",
            "pcm_s16le",
            str(out),
        ],
        check=True,
    )
    with out.open("rb") as wav:
        stamp = file_digest(wav, "sha256").hexdigest()
    row.update(
        abgerufen_utc=datetime.now(timezone.utc).isoformat(),
        original=path.name,
        datei=out.name,
        wav_sha256=stamp,
        bearbeitung="PCM-WAV, 48 kHz, 16 Bit",
    )
    # Preserve the exact HTML rights fields as well: some authors specify a particular credit line.
    row["rechte_original"] = pages[0]["imageinfo"][0]["extmetadata"]
    (dest / "quelle.json").write_text(json.dumps(row, ensure_ascii=False, indent=2), "utf8")
    author = row["namensnennung"] or row["urheber"]
    (dest / "Credits.txt").write_text(
        f"{row['titel']} — {author}\n{row['lizenz']} · {row['lizenz_url']}\n"
        f"Quelle {row['quelle']}\nPermanenter Nachweis {row['nachweis']}\nBearbeitung: {row['bearbeitung']}\n",
        "utf8",
    )
    with (dest / "audioquellen.csv").open("w", newline="", encoding="utf8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(
            ["datei", "herkunft", "urheber", "lizenz_oder_eigene_aufnahme", "nachweis", "bearbeitung"]
        )
        writer.writerow(
            [
                out.name,
                row["quelle"],
                author,
                row["lizenz"] + " " + row["lizenz_url"],
                row["nachweis"],
                row["bearbeitung"],
            ]
        )
    return row
