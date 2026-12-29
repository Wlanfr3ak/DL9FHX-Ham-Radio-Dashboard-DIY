#!/usr/bin/env python3
"""Baut vendor/cty/8q-qth.json aus der eQSL-Laenderliste MALDIVES (Malediven (8Q)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-maldives.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-mv/MV.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_8q_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^8Q\d")
EQSL = 'MALDIVES'
HTML = ROOT / "analysis" / "eqsl-maldives.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-mv/MV.txt"),
            ROOT / "vendor" / "cty" / "8q-qth.json",
            HTML,
        ) >= 0 else 1
    )
