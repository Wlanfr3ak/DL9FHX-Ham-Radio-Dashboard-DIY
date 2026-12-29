#!/usr/bin/env python3
"""Baut vendor/cty/s2-qth.json aus der eQSL-Laenderliste BANGLADESH (Bangladesch (S2/S3)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-bangladesh.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-bd/BD.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_s2_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^S[23]\d")
EQSL = 'BANGLADESH'
HTML = ROOT / "analysis" / "eqsl-bangladesh.html"

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-bd/BD.txt"),
            ROOT / "vendor" / "cty" / "s2-qth.json",
            HTML,
        ) >= 0 else 1
    )
