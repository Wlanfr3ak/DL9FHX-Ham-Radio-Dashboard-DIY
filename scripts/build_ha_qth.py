#!/usr/bin/env python3
"""Baut vendor/cty/ha-qth.json aus dem NMHH-Rufzeichenverzeichnis (Ungarn).

Eingaben (gitignoriert/nicht im Repo):
- analysis/nmhh-call-sign-book.xml — „Rádióamatőr hívójelkönyv" (nmhh.hu,
  Excel-SpreadsheetML-2003-XML, ISO-8859-2; spalten: Hívójel;Név;Ország;
  Város/City;utca;...)
- /tmp/geonames-hu/HU.txt — Geonames-HU-dump (orte mit lat/lon)

Matching: város -> geonames-ort (name + asciiname + alternatenames,
hoechste bevoelkerung gewinnt). ungarische ortsnamen sind weitgehend
eindeutig; admin1 (komitat) steht nicht im register.
Ausgabe: {call: {"ort": ..., "plz": "", "lat": ..., "lon": ...}} —
keine namen/strassen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_ha_qth.py [xml] [hu.txt]
"""

import json
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ha-qth.json"

_SS = "{urn:schemas-microsoft-com:office:spreadsheet}"


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum (ungarische akzente: ő/ű falten via NFD)."""
    folded = unicodedata.normalize("NFD", s.strip().lower())
    folded = "".join(c for c in folded if unicodedata.category(c) != "Mn")
    folded = folded.replace("ő", "o").replace("ű", "u")  # doppelakut: NFD laesst basis
    return re.sub(r"[^a-z0-9]", "", folded)


def load_places(path: Path) -> dict:
    """{ortsname: (lat, lon, pop)} — name + asciiname + alternates, pop-max."""
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or c[6] != "P":
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        for nm in names:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def iter_rows(xml_path: Path):
    """spreadsheetml-2003 -> zeilen als zellenliste (ss:Index-luecken beachtet)."""
    for _, row in ET.iterparse(str(xml_path), events=("end",)):
        if row.tag != _SS + "Row":
            continue
        cells: dict[int, str] = {}
        pos = 0
        for cell in row:
            idx = cell.get(_SS + "Index")
            pos = int(idx) - 1 if idx else pos
            data = cell.find(_SS + "Data")
            cells[pos] = (data.text or "") if data is not None else ""
            pos += 1
        yield [cells.get(i, "") for i in range(max(cells) + 1)] if cells else []
        row.clear()


def main() -> int:
    xml_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/nmhh-call-sign-book.xml"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-hu/HU.txt")

    places = load_places(geo_path)

    out, miss = {}, 0
    for i, row in enumerate(iter_rows(xml_path)):
        if i == 0 or len(row) < 4:  # header bzw. leerzeilen
            continue
        call = row[0].strip().upper()
        city = row[3].strip()
        if not call or not city:
            continue
        hit = places.get(norm(city))
        if hit is None:
            miss += 1
            continue
        out[call] = {
            "ort": city, "plz": "",
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({miss} orte ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
