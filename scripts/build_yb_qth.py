#!/usr/bin/env python3
"""Baut vendor/cty/yb-qth.json aus der eQSL-Laenderliste INDONESIA (Indonesien (YB-YH/7A-7I/8A-8I)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-indonesia.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-id/ID.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_yb_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^(?:Y[B-H]|[78][A-I])\d")
# bezirke/provinz-angaben -> hauptstadt bzw. geonames-name
CITY_ALIAS = {
    "jakartaselatan": "jakarta", "jakartatimur": "jakarta",
    "jakartautara": "jakarta", "jakartabarat": "jakarta",
    "jakartapusat": "jakarta", "southjakarta": "jakarta",
    "eastjakarta": "jakarta", "westjakarta": "jakarta",
    "northjakarta": "jakarta", "centraljakarta": "jakarta",
    "jawatimur": "surabaya", "eastjava": "surabaya",
    "jawabarat": "bandung", "westjava": "bandung",
    "jawatengah": "semarang", "centraljava": "semarang",
    "southkalimantan": "banjarmasin", "kalimantanselatan": "banjarmasin",
    "westsumatera": "padang", "sumaterabarat": "padang",
    "sumaterautara": "medan", "northsumatra": "medan",
    "singarajabali": "singaraja", "bukittinggiwestsumatera": "bukittinggi",
}
EQSL = 'INDONESIA'
HTML = ROOT / "analysis" / "eqsl-indonesia.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-id/ID.txt"),
            ROOT / "vendor" / "cty" / "yb-qth.json",
            HTML,
            city_alias=CITY_ALIAS,
        ) >= 0 else 1
    )
