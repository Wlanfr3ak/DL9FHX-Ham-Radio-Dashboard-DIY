#!/usr/bin/env python3
"""Baut vendor/cty/ja-qth.json aus dem japanischen Offline-Callbook.

Eingaben (gitignoriert/nicht im Repo):
- analysis/ja-callbook.csv — offline-callbook-ja (motobayashi.net,
  spalten: Call, JCC#, Prefecture, City/Gun, AJA#, Ward/Town/Village, ...)
- /tmp/geonames-jp/JP.txt — Geonames-JP-dump (orte mit lat/lon)
- /tmp/admin1.txt — Geonames admin1CodesASCII (prefecture -> JP.admin1)

Strategie: ward/town -> city/gun -> praefektur-hauptstadt (PPLA).
Ausgabe: {call: {"ort": ..., "lat": ..., "lon": ...}} — gitignoriert.

Aufruf: python3 scripts/build_ja_qth.py [csv] [jp.txt] [admin1.txt]
"""

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ja-qth.json"

SUFFIX_RE = re.compile(r"[- ](shi|ku|machi|mura|son|cho|gun)$", re.I)


def norm(s: str) -> str:
    return SUFFIX_RE.sub("", s.strip().lower())


def load_geo(jp_path: Path, admin_path: Path):
    """-> ({pref_name: code}, {(code,ort): (lat,lon,pop)},
    {code: (lat,lon)} praefektur-fallback via PPLA-sitz)."""
    pref_code = {}
    for line in admin_path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 4 and c[0].startswith("JP."):
            pref_code[c[1].lower()] = c[0][3:]
    places: dict[tuple, tuple] = {}
    pref_cap: dict[str, tuple] = {}
    for line in jp_path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18:
            continue
        name, fcode, admin1 = c[1], c[7], c[10]
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        if fcode == "PPLA":  # praefektur-hauptstadt
            pref_cap[admin1] = (lat, lon)
        if not fcode.startswith("PPL"):
            continue
        key = (admin1, name.lower())
        if key not in places or pop > places[key][2]:
            places[key] = (lat, lon, pop)
        if c[2] != name:  # asciiname zusaetzlich
            key = (admin1, c[2].lower())
            if key not in places or pop > places[key][2]:
                places[key] = (lat, lon, pop)
    return pref_code, places, pref_cap


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/ja-callbook.csv"
    jp_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-jp/JP.txt")
    admin_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")

    pref_code, places, pref_cap = load_geo(jp_path, admin_path)

    out, fallback, miss = {}, 0, 0
    seen: set[str] = set()
    with csv_path.open(encoding="utf-8-sig") as f:
        for rec in csv.DictReader(f):
            call = (rec.get("Call") or "").strip().upper()
            if not call or call in seen:
                continue
            seen.add(call)
            pref = (rec.get("Prefecture") or "").strip()
            code = pref_code.get(pref.lower())
            if code is None:
                miss += 1
                continue
            ward = (rec.get("Ward/Town/Village") or "").strip()
            city = (rec.get("City/Gun") or "").strip()
            coord = None
            for cand in (ward, city):
                if cand:
                    hit = places.get((code, cand.lower())) or places.get((code, norm(cand)))
                    if hit:
                        coord = hit
                        break
            if coord is None:  # praefektur-zentroid
                coord = (*pref_cap.get(code, (0, 0)), 0)
                fallback += 1
                if coord[0] == 0:
                    miss += 1
                    continue
            out[call] = {
                "ort": ward or city or pref,
                "plz": "",
                "lat": round(coord[0], 4),
                "lon": round(coord[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({len(seen)} einzigartige calls; {fallback} praefektur-fallback; {miss} unlösbar)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
