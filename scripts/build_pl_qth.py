#!/usr/bin/env python3
"""Baut vendor/cty/pl-qth.json aus dem UKE-Amateurfunkregister (Polen).

Eingaben (gitignoriert/nicht im Repo):
- analysis/uke-individuals.csv — export.csv von amator.uke.gov.pl
  (CP1250, felder: number;valid_to;call_sign;category;power;station_location)
- /tmp/geonames-pl-dump/PL.txt — Geonames-PL-dump (orte mit lat/lon)

Matching: stationsort -> geonames-ort (hoechste bevoelkerung gewinnt).
Ausgabe: {call: {"ort": ..., "lat": ..., "lon": ...}} — gitignoriert.

Aufruf: python3 scripts/build_pl_qth.py [csv] [pl-dump]
"""

import csv
import json
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "pl-qth.json"


def norm(s: str) -> str:
    """diakritikfrei-klein fuer robustes matching."""
    return "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    ).replace("ł", "l")


def load_places(path: Path) -> dict:
    """{ortsname: (lat, lon, pop)} — name + asciiname, pop-max gewinnt."""
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        for nm in {norm(c[1]), norm(c[2])}:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/uke-individuals.csv"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-pl-dump/PL.txt")

    places = load_places(geo_path)
    out, miss = {}, 0
    with csv_path.open(encoding="cp1250", errors="replace") as f:
        for rec in csv.DictReader(f, delimiter=";"):
            call = (rec.get("call_sign") or "").strip().upper()
            loc = (rec.get("station_location") or "").strip()
            if not call or not loc:
                continue
            hit = places.get(norm(loc))
            if hit is None:
                miss += 1
                continue
            out[call] = {
                "ort": loc, "plz": "",
                "lat": round(hit[0], 4), "lon": round(hit[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({miss} orte ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
