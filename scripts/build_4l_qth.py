#!/usr/bin/env python3
"""Baut vendor/cty/4l-qth.json aus der eQSL-Laenderliste GEORGIA (Georgien (4L)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-georgia.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-ge/GE.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_4l_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^4L\d")
EQSL = 'GEORGIA'
HTML = ROOT / "analysis" / "eqsl-georgia.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-ge/GE.txt"),
            ROOT / "vendor" / "cty" / "4l-qth.json",
            HTML,
        ) >= 0 else 1
    )
