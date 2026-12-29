#!/usr/bin/env python3
"""Baut vendor/cty/9a-qth.json aus dem HRS-Callbook (Kroatien).

Eingaben (gitignoriert/nicht im Repo):
- analysis/hrs-9a-callbook.html — https://www.hamradio.hr/callbook/
  (Hrvatski radioamaterski savez; html-tabelle:
  Pozivna oznaka|Ime|Adresa; adresse enthaelt „<strasse>, <plz> <ort>")
- /tmp/geonames-hr/HR.txt — Geonames-HR-dump (orte mit lat/lon)

Matching: ort (teil nach 5-stelliger PLZ) -> geonames-ort (name+
asciiname+alternatenames, pop-max). Duplikate: letzter eintrag gewinnt.
Ausgabe: {call: {"ort": ..., "plz": ..., "lat": ..., "lon": ...}} —
keine namen/adressen (Regel 9); die datei ist gitignoriert.
Hinweis: das callbook deckt nicht alle 9A-lizenzen ab (stand seite).

Aufruf: python3 scripts/build_9a_qth.py [html] [hr.txt]
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "9a-qth.json"

CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
TAG_RE = re.compile(r"<[^>]*>")
PLZ_ORT_RE = re.compile(r"\b(\d{5})\s+([^,;]+)")
CALL_RE = re.compile(r"^9A\d")


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum (kroat. diakritika: čćšžđ)."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    folded = folded.replace("đ", "d")
    return re.sub(r"[^a-z0-9]", "", folded)


def load_places(path: Path) -> dict:
    """{ortsname: (lat, lon, pop)} — name + asciiname + alternatenames."""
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
    html_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/hrs-9a-callbook.html"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-hr/HR.txt")

    places = load_places(geo_path)
    txt = html_path.read_text(encoding="utf-8")

    out, miss = {}, 0
    for row_html in ROW_RE.findall(txt):
        cells = [TAG_RE.sub("", c).strip() for c in CELL_RE.findall(row_html)]
        if len(cells) < 3 or not CALL_RE.match(cells[0].upper()):
            continue
        call, addr = cells[0].upper(), cells[2]
        m = PLZ_ORT_RE.search(addr)
        if not m:
            miss += 1
            continue
        plz, ort = m.group(1), m.group(2).strip()
        hit = places.get(norm(ort))
        if hit is None:
            miss += 1
            continue
        out[call] = {
            "ort": ort, "plz": plz,
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({miss} ohne plz-ort/geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
