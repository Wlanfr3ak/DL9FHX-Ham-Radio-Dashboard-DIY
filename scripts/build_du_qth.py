#!/usr/bin/env python3
"""Baut vendor/cty/du-qth.json aus der eQSL-Laenderliste PHILIPPINES (Philippinen (DU-DZ/4D-4I)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-philippines.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-ph/PH.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_du_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^(?:D[U-Z]|4[D-I])\d")
EQSL = 'PHILIPPINES'
HTML = ROOT / "analysis" / "eqsl-philippines.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-ph/PH.txt"),
            ROOT / "vendor" / "cty" / "du-qth.json",
            HTML,
        ) >= 0 else 1
    )
