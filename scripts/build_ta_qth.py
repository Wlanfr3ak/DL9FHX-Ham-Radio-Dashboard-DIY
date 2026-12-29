#!/usr/bin/env python3
"""Baut vendor/cty/ta-qth.json aus der ARC-DMR-Kontaktliste (Tuerkei).

Quelle (gitignoriert/nicht im Repo):
- analysis/tr-dmr-contact.csv — https://dmr.radio.org.tr/download/anytone
  (ARC - Amatoer Radyocular Dernegi; DMR-contact-list fuer TR+Zypern,
  felder: No.,Radio ID,Callsign,Name,City,...; "Bilinmiyor"=unbekannt)
- /tmp/geonames-tr/TR.txt — Geonames-TR-dump (orte mit lat/lon)

Matching: city -> geonames-ort (name+asciiname+alternatenames, pop-max).
Nur calls mit TA/TB/TC/TD/YM-prefix. name/remarks werden NICHT
uebernommen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_ta_qth.py [csv] [tr.txt]
"""

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ta-qth.json"

CALL_RE = re.compile(r"^(?:T[A-D]|YM|YI)\d")
SKIP_CITY = {"", "bilinmiyor", "unknown", "-"}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum (tuerk. sonderzeichen)."""
    s = s.strip().lower().replace("ı", "i").replace("İ", "i")
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_places(path: Path) -> dict:
    """{ortsname-norm: (lat, lon, pop)} — pop-max gewinnt."""
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        for nm in {norm(c[1]), norm(c[2])} | {norm(a) for a in c[3].split(",")}:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/tr-dmr-contact.csv"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-tr/TR.txt")

    places = load_places(geo_path)
    out, miss = {}, 0
    with csv_path.open(encoding="utf-8-sig", errors="replace") as f:
        for rec in csv.DictReader(f):
            call = (rec.get("Callsign") or "").strip().upper()
            city = (rec.get("City") or "").strip()
            if not CALL_RE.match(call) or norm(city) in SKIP_CITY:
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
    print(f"({miss} staedte ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
