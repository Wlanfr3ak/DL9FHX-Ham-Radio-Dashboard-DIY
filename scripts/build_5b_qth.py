#!/usr/bin/env python3
"""Baut vendor/cty/5b-qth.json aus der eQSL-Laenderliste CYPRUS (Zypern (5B/C4/H2/P3)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-cyprus.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-cy/CY.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_5b_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^(?:5B|C4|H2|P3)\d")
EQSL = 'CYPRUS'
HTML = ROOT / "analysis" / "eqsl-cyprus.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-cy/CY.txt"),
            ROOT / "vendor" / "cty" / "5b-qth.json",
            HTML,
        ) >= 0 else 1
    )
