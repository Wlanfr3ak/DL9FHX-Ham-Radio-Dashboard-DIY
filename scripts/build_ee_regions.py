#!/usr/bin/env python3
"""Baut vendor/cty/ee-regions.json (Estland, ES0-ES8).

Grundlage: estnische amateurfunk-regelung (ERAUe/ECPTRA) — die ziffer
nach ES kodiert die grafschaft(sgruppe):
  0 = Hiiumaa, Saaremaa, westliche inseln
  1 = Tallinn
  2 = Harju
  3 = Lääne, Rapla, Järva
  4 = Lääne-Viru, Ida-Viru
  5 = Jõgeva, Tartu
  6 = Põlva, Valga, Võru
  7 = Viljandi
  8 = Pärnu
  (9 = sonderlizenzen — entfaellt)

enthaelt keine personendaten -> committbar.

Aufruf: python3 scripts/build_ee_regions.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ee-regions.json"

REGIONS = {
    "0": {"name": "Hiiumaa/Saaremaa/Inseln", "lat": 58.7, "lon": 22.8},
    "1": {"name": "Tallinn", "lat": 59.44, "lon": 24.75},
    "2": {"name": "Harju", "lat": 59.3, "lon": 25.3},
    "3": {"name": "Lääne/Rapla/Järva", "lat": 58.9, "lon": 24.6},
    "4": {"name": "Lääne-Viru/Ida-Viru", "lat": 59.35, "lon": 26.9},
    "5": {"name": "Jõgeva/Tartu", "lat": 58.4, "lon": 26.7},
    "6": {"name": "Põlva/Valga/Võru", "lat": 57.9, "lon": 26.8},
    "7": {"name": "Viljandi", "lat": 58.36, "lon": 25.6},
    "8": {"name": "Pärnu", "lat": 58.4, "lon": 24.5},
}


def main() -> int:
    out = {
        "_kommentar": "Estland: ziffer nach ES kodiert die grafschaft(sgruppe) "
                      "laut ECPTRA-regelung. zentroide der grafschaften. "
                      "ES9=sonderlizenzen entfaellt.",
    }
    out.update(REGIONS)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(REGIONS)} regionen -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
