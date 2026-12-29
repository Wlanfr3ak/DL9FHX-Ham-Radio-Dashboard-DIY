#!/usr/bin/env python3
"""Baut vendor/cty/9m-qth.json aus der eQSL-Laenderliste WEST MALAYSIA/EAST MALAYSIA (Malaysia (9M/9W)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-westmalaysia.html, eqsl-eastmalaysia.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-my/MY.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_9m_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^9[MW]\d")
EQSL = ['WEST MALAYSIA', 'EAST MALAYSIA']
HTML = [ROOT / "analysis" / "eqsl-westmalaysia.html", ROOT / "analysis" / "eqsl-eastmalaysia.html"]

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-my/MY.txt"),
            ROOT / "vendor" / "cty" / "9m-qth.json",
            HTML,
        ) >= 0 else 1
    )
