#!/usr/bin/env python3
"""Baut vendor/cty/ok-qth.json aus dem Community-Callbook OK (Tschechien).

Eingaben (gitignoriert/nicht im Repo):
- analysis/callbookOK_2025.01.xls — callbookOK von ok1vei.com (BIFF-xls,
  cp1250; spalten: CALL;TITUL;FAMILY NAME;NAME;STREET;CITY;POST CODE;
  E_MAIL;GRID; „Silent key"-zeilen werden uebersprungen)
- /tmp/geonames-cz/CZ.txt — Geonames-CZ-dump (orte mit lat/lon)

Konvertierung: xls2csv (catdoc-paket, analog zu pdftotext bei den
pdf-basierten skripten). Matching: 6-stelliger GRID-locator ->
locator-zentrum (ca. 5 km); sonst CITY -> geonames-ort (pop-max),
district-nummern („Hradec Králové 11") werden abgeschnitten.
Ausgabe: {call: {"ort": ..., "plz": ..., "lat": ..., "lon": ...}} —
keine namen/adressen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_ok_qth.py [xls] [cz.txt]
"""

import csv
import io
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ok-qth.json"

GRID_RE = re.compile(r"^[A-R]{2}\d{2}[A-X]{2}$", re.IGNORECASE)
DISTRICT_RE = re.compile(r"\s+\d{1,2}$")  # „Praha 4", „Brno 12"
CALL_RE = re.compile(r"^(OK|OL)\d")


def norm(s: str) -> str:
    """diakritikfrei-klein fuer robustes matching."""
    return "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )


def grid_center(grid: str) -> tuple[float, float]:
    """maidenhead-locator (4/6 stellen) -> zentrum (lat, lon)."""
    g = grid.upper()
    lon = (ord(g[0]) - 65) * 20 - 180
    lat = (ord(g[1]) - 65) * 10 - 90
    lon += int(g[2]) * 2
    lat += int(g[3])
    if len(g) >= 6:
        lon += (ord(g[4]) - 65) / 12 + 1 / 24
        lat += (ord(g[5]) - 65) / 24 + 1 / 48
    else:
        lon += 1
        lat += 0.5
    return lat, lon


def load_places(path: Path) -> dict:
    """{ortsname: (lat, lon, pop)} — name + asciiname + alternatenames, pop-max."""
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        nms = {norm(c[1]), norm(c[2])} | {norm(a) for a in c[3].split(",")}
        for nm in nms:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def main() -> int:
    xls = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/callbookOK_2025.01.xls"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-cz/CZ.txt")

    places = load_places(geo_path)
    raw = subprocess.run(
        ["xls2csv", "-x", str(xls), "-s", "cp1250", "-d", "utf-8"],
        capture_output=True, text=True, check=True,
    ).stdout

    out, n_grid, miss = {}, 0, 0
    for row in csv.reader(io.StringIO(raw)):
        if len(row) < 7:
            continue
        call = row[0].strip().upper()
        if not CALL_RE.match(call):
            continue
        city, plz, grid = row[5].strip(), row[6].strip(), row[8].strip() if len(row) > 8 else ""
        if not city or "silent key" in " ".join(row).lower():
            continue
        coord = None
        if GRID_RE.match(grid):
            cand = grid_center(grid)
            # plausibilitaet: locator muss in tschechien liegen
            # (falsche/auslaendische grids -> city-fallback)
            if 48.55 < cand[0] < 51.1 and 12.0 < cand[1] < 18.9:
                coord = cand
                n_grid += 1
        if coord is None:
            hit = places.get(norm(DISTRICT_RE.sub("", city)))
            if hit:
                coord = hit
        if coord is None:
            miss += 1
            continue
        out[call] = {
            "ort": city, "plz": plz,
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_grid} via locator; {miss} orte ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
