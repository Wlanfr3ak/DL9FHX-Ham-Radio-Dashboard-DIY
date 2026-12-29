#!/usr/bin/env python3
"""Baut vendor/cty/e6-qth.json aus der eQSL-Laenderliste NIUE (Niue (E6)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-niue.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-nu/NU.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_e6_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^E6[A-Z0-9]")
CITY_ALIAS = {"niue": "alofi", "niueisland": "alofi"}
EQSL = 'NIUE'
HTML = ROOT / "analysis" / "eqsl-niue.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-nu/NU.txt"),
            ROOT / "vendor" / "cty" / "e6-qth.json",
            HTML,
            city_alias=CITY_ALIAS,
        ) >= 0 else 1
    )
