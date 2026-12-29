#!/usr/bin/env python3
"""Baut vendor/cty/dl-qth.json aus der BNetzA-Rufzeichenliste (PDF).

Eingaben (beide gitignoriert, nicht im Repo):
- analysis/bnetza/rufzeichenliste-raw.txt  — `pdftotext` (Rohmodus) des
  offiziellen PDFs von data.bundesnetzagentur.de
- /tmp/geonames-de/DE.txt  — Geonames-PLZ-Tabelle (download.geonames.org)

Ausgabe: {call: {"plz": ..., "lat": ..., "lon": ...}} — NUR Rufzeichen,
PLZ und PLZ-Zentroid. Namen und Strassen (personenbezogene Daten) werden
nicht gespeichert; die Datei ist gitignoriert (Regel 9).

Aufruf: python3 scripts/build_dl_qth.py [rohtext] [geonames-txt]
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "dl-qth.json"

# eintrag-start: "DA1AA, A, Name" — klasse ist einzelbuchstabe
ENTRY_RE = re.compile(r"^([A-Z]{1,3}\d[A-Z]{1,7}), ([A-Z]), ")
CALL_RE = re.compile(r"^D[A-Z]\d[A-Z]{1,6}$")
PLZ_RE = re.compile(r"\b(\d{5})\b")


def parse_entries(text_path: Path) -> dict:
    """Rohtext -> {call: plz}. Eintraege wickeln sich ueber Zeilen;
    alles zwischen zwei eintrag-starts gehoert zum vorherigen eintrag."""
    entries: dict[str, str] = {}
    current: str | None = None
    buf: list[str] = []

    def flush() -> None:
        if current is None:
            return
        m = PLZ_RE.search(" ".join(buf))
        if m:
            entries[current] = m.group(1)

    for line in text_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        m = ENTRY_RE.match(line)
        if m and CALL_RE.match(m.group(1)):
            flush()
            current = m.group(1)
            buf = [line]
        elif current is not None:
            buf.append(line)
    flush()
    return entries


def load_plz_coords(geo_path: Path) -> dict:
    """Geonames-PLZ-Tabelle -> {plz: (lat, lon)} als mittelwert der orte."""
    sums: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0])
    for line in geo_path.read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) < 11 or cols[0] != "DE":
            continue
        try:
            plz, lat, lon = cols[1], float(cols[9]), float(cols[10])
        except ValueError:
            continue
        acc = sums[plz]
        acc[0] += lat
        acc[1] += lon
        acc[2] += 1
    return {plz: (s[0] / s[2], s[1] / s[2]) for plz, s in sums.items()}


def main() -> int:
    text_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/bnetza/rufzeichenliste-raw.txt"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-de/DE.txt")

    entries = parse_entries(text_path)
    plz_map = load_plz_coords(geo_path)

    out, no_plz, no_geo = {}, 0, 0
    all_calls = ENTRY_RE
    # statistik: auch calls ohne adresse zaehlen -> parse nochmal roh
    total_calls = len(entries)
    for call, plz in entries.items():
        coord = plz_map.get(plz)
        if coord is None:
            no_geo += 1
            continue
        out[call] = {"plz": plz, "lat": round(coord[0], 4), "lon": round(coord[1], 4)}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({total_calls} calls mit adresse; {no_geo} plz ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
