#!/usr/bin/env python3
"""Baut vendor/cty/us-qth.json aus der FCC-ULS-Amateurlizenzdatenbank.

Eingaben (gitignoriert, nicht im Repo):
- analysis/fcc-uls/HD.dat  — l_amat.zip (data.fcc.gov), status-spalte
- analysis/fcc-uls/EN.dat  — adressen (city/state/zip)
- /tmp/geonames-us/US.txt  — Geonames-US-PLZ-Tabelle

Ausgabe: {call: {"ort": stadt, "plz": zip, "lat": ..., "lon": ...}} —
keine namen/strassen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_us_qth.py [hd.dat] [en.dat] [us.txt]
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "us-qth.json"


def load_zip_coords(path: Path) -> tuple[dict, dict]:
    """-> ({zip: (lat,lon)}, {state-abbr: (lat,lon)}) centroid-fallback."""
    zip_sums: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0])
    st_sums: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0])
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 11 or c[0] != "US":
            continue
        try:
            lat, lon = float(c[9]), float(c[10])
        except ValueError:
            continue
        for table, key in ((zip_sums, c[1]), (st_sums, c[4])):
            acc = table[key]
            acc[0] += lat
            acc[1] += lon
            acc[2] += 1
    avg = lambda s: (s[0] / s[2], s[1] / s[2])
    return ({k: avg(v) for k, v in zip_sums.items()},
            {k: avg(v) for k, v in st_sums.items()})


def active_calls(hd_path: Path) -> set:
    """HD.dat: feld 5 = call, feld 6 = status (A = aktiv)."""
    out = set()
    with hd_path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith("HD|"):
                continue
            p = line.split("|")
            if len(p) > 5 and p[5] == "A":
                out.add(p[4].strip().upper())
    return out


def main() -> int:
    hd_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/fcc-uls/HD.dat"
    en_path = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "analysis/fcc-uls/EN.dat"
    geo_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/geonames-us/US.txt")

    active = active_calls(hd_path)
    zip_map, st_map = load_zip_coords(geo_path)

    out, no_geo = {}, 0
    with en_path.open(encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith("EN|"):
                continue
            p = line.split("|")
            if len(p) < 19:
                continue
            call = p[4].strip().upper()
            if call not in active:
                continue
            city, state, zipcode = p[16].strip(), p[17].strip(), p[18].strip()[:5]
            coord = zip_map.get(zipcode) or st_map.get(state)
            if coord is None:
                no_geo += 1
                continue
            out[call] = {
                "ort": city.title(), "plz": zipcode,
                "lat": round(coord[0], 4), "lon": round(coord[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({len(active)} aktive lizenzen; {no_geo} ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
