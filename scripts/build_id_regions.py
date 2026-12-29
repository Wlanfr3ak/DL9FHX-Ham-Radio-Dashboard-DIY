#!/usr/bin/env python3
"""Baut vendor/cty/id-regions.json (Indonesien, YB-YH + 7A-7I + 8A-8I).

Grundlage: Permenkominfo 2018 Lampiran V (call-area-schema der ORARI/
SDPPI-rufzeichen) — die ziffer nach dem praefix kodiert die call area:
  0 = DKI Jakarta
  1 = Jawa Barat, Banten
  2 = Jawa Tengah, DI Yogyakarta
  3 = Jawa Timur
  4 = Jambi, Sumatera Selatan, Bangka Belitung, Bengkulu, Lampung
  5 = Sumatera Barat, Riau (+ Kep. Riau)
  6 = Aceh, Sumatera Utara
  7 = Kalimantan (alle provinzen)
  8 = Sulawesi, Maluku, Maluku Utara (+ Gorontalo, Sulbar)
  9 = Bali, Nusa Tenggara, Papua

Feinere suffix-bereiche je provinz existieren, sind aber im
digit-schema nicht abbildbar (modus kennt nur eine ziffer). SDPPI-
register (iar-ikrap.postel.go.id) blockt nicht-ID-zugriffe -> regions-
fallback. enthaelt keine personendaten -> committbar.

Aufruf: python3 scripts/build_id_regions.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "id-regions.json"

# call-area-ziffer -> region (zentroide der provinz-gruppe)
REGIONS = {
    "0": {"name": "DKI Jakarta", "lat": -6.2, "lon": 106.85},
    "1": {"name": "Jawa Barat/Banten", "lat": -6.55, "lon": 107.0},
    "2": {"name": "Jawa Tengah/Yogyakarta", "lat": -7.1, "lon": 110.3},
    "3": {"name": "Jawa Timur", "lat": -7.4, "lon": 112.4},
    "4": {"name": "Sumatera Selatan/Jambi/Lampung/Bengkulu/Babel", "lat": -3.3, "lon": 104.4},
    "5": {"name": "Sumatera Barat/Riau", "lat": -0.2, "lon": 100.9},
    "6": {"name": "Aceh/Sumatera Utara", "lat": 3.9, "lon": 97.7},
    "7": {"name": "Kalimantan", "lat": -0.5, "lon": 113.5},
    "8": {"name": "Sulawesi/Maluku", "lat": -2.4, "lon": 122.5},
    "9": {"name": "Bali/Nusa Tenggara/Papua", "lat": -6.5, "lon": 125.0},
}


def main() -> int:
    out = {
        "_kommentar": "Indonesien: ziffer nach dem praefix (YB-YH, 7A-7I, 8A-8I) "
                      "kodiert die ORARI-call-area (Permenkominfo 2018 lampiran V). "
                      "zentroide der provinzgruppen, grob (area 8/9 sehr gross).",
    }
    out.update(REGIONS)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(REGIONS)} regionen -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
