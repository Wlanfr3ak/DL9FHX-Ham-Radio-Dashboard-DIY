#!/usr/bin/env python3
"""Baut vendor/cty/4j-qth.json aus der eQSL-Laenderliste AZERBAIJAN (Aserbaidschan (4J/4K)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-azerbaijan.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-az/AZ.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_4j_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^4[JK]\d")
EQSL = 'AZERBAIJAN'
HTML = ROOT / "analysis" / "eqsl-azerbaijan.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-az/AZ.txt"),
            ROOT / "vendor" / "cty" / "4j-qth.json",
            HTML,
        ) >= 0 else 1
    )
