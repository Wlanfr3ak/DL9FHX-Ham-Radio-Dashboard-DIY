#!/usr/bin/env python3
"""Baut vendor/cty/ph-regions.json (Philippinen, DU-DZ + 4D-4I).

Grundlage: NTC MC 03-08-2012 / Office Order 108-12-2012 — die ziffer
nach dem praefix kodiert den amateur-radio-district:
  1 = NCR + CALABARZON (IV-A) + MIMAROPA (IV-B)
  2 = Ilocos (I) + Cagayan Valley (II) + CAR
  3 = Central Luzon (III)
  4 = Bicol (V)
  5 = Eastern Visayas (VIII)
  6 = Western Visayas (VI)
  7 = Central Visayas (VII)
  8 = Zamboanga (IX) + Northern Mindanao (X) + SOCCSKSARGEN (XII) + BARMM
  9 = Davao (XI) + CARAGA (XIII)
  (0 = sonder/dxpedition — entfaellt)

regionale NTC-lizenzlisten (z.b. region7.ntc.gov.ph/information/licences)
enthalten nur namen ohne ort und bestaetigen das schema. enthaelt keine
personendaten -> committbar.

Aufruf: python3 scripts/build_ph_regions.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ph-regions.json"

# district-ziffer -> region (zentroide)
REGIONS = {
    "1": {"name": "NCR/Calabarzon/Mimaropa (Manila)", "lat": 14.4, "lon": 121.0},
    "2": {"name": "Ilocos/Cagayan Valley/CAR", "lat": 16.8, "lon": 121.3},
    "3": {"name": "Central Luzon", "lat": 15.2, "lon": 120.7},
    "4": {"name": "Bicol", "lat": 13.3, "lon": 123.5},
    "5": {"name": "Eastern Visayas", "lat": 11.4, "lon": 125.0},
    "6": {"name": "Western Visayas", "lat": 11.0, "lon": 122.7},
    "7": {"name": "Central Visayas (Cebu)", "lat": 10.1, "lon": 123.9},
    "8": {"name": "Zamboanga/Nord-Mindanao/Soccsksargen", "lat": 7.3, "lon": 123.6},
    "9": {"name": "Davao/Caraga", "lat": 8.0, "lon": 125.6},
}


def main() -> int:
    out = {
        "_kommentar": "Philippinen: ziffer nach dem praefix (DU-DZ, 4D-4I) kodiert "
                      "den NTC-amateur-radio-district (MC 03-08-2012). zentroide "
                      "der regionen, grob (district 8 sehr gross).",
    }
    out.update(REGIONS)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(REGIONS)} regionen -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
