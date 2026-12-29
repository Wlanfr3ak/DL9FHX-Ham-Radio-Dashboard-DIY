#!/usr/bin/env python3
"""Baut vendor/cty/z3-qth.json aus der eQSL-Laenderliste NORTH MACEDONIA (REPUBLIC OF) (Nordmazedonien (Z3)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-macedonia.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-mk/MK.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_z3_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^Z3\d")
EQSL = 'NORTH MACEDONIA (REPUBLIC OF)'
HTML = ROOT / "analysis" / "eqsl-macedonia.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-mk/MK.txt"),
            ROOT / "vendor" / "cty" / "z3-qth.json",
            HTML,
        ) >= 0 else 1
    )
