#!/usr/bin/env python3
"""Baut vendor/cty/9n-qth.json aus der eQSL-Laenderliste NEPAL (Nepal (9N)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-nepal.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-np/NP.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_9n_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^9N\d")
EQSL = 'NEPAL'
HTML = ROOT / "analysis" / "eqsl-nepal.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-np/NP.txt"),
            ROOT / "vendor" / "cty" / "9n-qth.json",
            HTML,
        ) >= 0 else 1
    )
