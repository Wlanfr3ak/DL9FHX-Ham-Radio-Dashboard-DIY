#!/usr/bin/env python3
"""Baut vendor/cty/tw-regions.json (Taiwan, BV/BM/BN/BO/BP/BQ/BU/BX).

Grundlage: 業餘無線電人員及電臺管理辦法 §27 (NCC) — die ziffer nach dem
praefix kodiert die region der station:
  0 = temporaere station (uebersprungen)
  1 = Keelung, Yilan
  2 = Taipei, New Taipei
  3 = Taoyuan, Hsinchu
  4 = Miaoli, Taichung
  5 = Changhua, Nantou, Yunlin
  6 = Chiayi, Tainan
  7 = Kaohsiung
  8 = Pingtung, Taitung, Hualien
  9 = inseln ausserhalb der hauptinsel (Penghu/Kinmen/Matsu)

Hintergrund: das NCC-lizenzregister (api.ncc.gov.tw/uploaddowndoc) ist
hinter einer cookie/js-pruefung und fuer curl nicht erreichbar; das
ziffern-schema ist amtlich dokumentiert und liefert regionale genauigkeit
(ca. 30-80 km). enthaelt keine personenbezogenen daten -> committbar.

Aufruf: python3 scripts/build_tw_regions.py
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "tw-regions.json"

# ziffer -> region (zentroide aus den genannten stadt-/landkreisen)
REGIONS = {
    "1": {"name": "Keelung/Yilan", "lat": 24.9, "lon": 121.75},
    "2": {"name": "Taipei/New Taipei", "lat": 25.0, "lon": 121.5},
    "3": {"name": "Taoyuan/Hsinchu", "lat": 24.85, "lon": 121.1},
    "4": {"name": "Miaoli/Taichung", "lat": 24.4, "lon": 120.8},
    "5": {"name": "Changhua/Nantou/Yunlin", "lat": 23.9, "lon": 120.65},
    "6": {"name": "Chiayi/Tainan", "lat": 23.2, "lon": 120.3},
    "7": {"name": "Kaohsiung", "lat": 22.7, "lon": 120.35},
    "8": {"name": "Pingtung/Taitung/Hualien", "lat": 23.3, "lon": 121.0},
    "9": {"name": "Penghu/Kinmen/Matsu (Inseln)", "lat": 24.4, "lon": 119.3},
}


def main() -> int:
    out = {
        "_kommentar": "Taiwan: ziffer nach dem praeifix (B?n...) kodiert die "
                      "region gemaess NCC-ordnung §27. zentroide, ca. 30-80 km. "
                      "0=temporaer entfaellt. BX*=relaisfunkstellen.",
    }
    out.update(REGIONS)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(REGIONS)} regionen -> {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
