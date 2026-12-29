#!/usr/bin/env python3
"""Baut vendor/cty/9v-qth.json aus der eQSL-Laenderliste SINGAPORE (Singapur (9V/S6)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-singapore.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-sg/SG.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_9v_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^(?:9V|S6)\d")
EQSL = 'SINGAPORE'
HTML = ROOT / "analysis" / "eqsl-singapore.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-sg/SG.txt"),
            ROOT / "vendor" / "cty" / "9v-qth.json",
            HTML,
        ) >= 0 else 1
    )
