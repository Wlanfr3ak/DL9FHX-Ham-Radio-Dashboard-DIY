#!/usr/bin/env python3
"""Baut vendor/cty/e5-qth.json aus der eQSL-Laenderliste S. COOK ISL./N. COOK ISL. (Cookinseln (E5)).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-scook.html, eqsl-ncook.html — eqsl.cc/QSLCARD/CountryList.cfm
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  stationen des landes, max. 500 zeilen je liste).
- /tmp/geonames-ck/CK.txt — Geonames-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_e5_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^E5\d")
# insel-/gruppennamen -> hauptort (geonames hat dort nur doerfer)
CITY_ALIAS = {
    "rarotonga": "avarua", "rarotongaisland": "avarua",
    "southerncookislands": "avarua", "rarotongacookislands": "avarua",
}
EQSL = ['S. COOK ISL.', 'N. COOK ISL.']
HTML = [ROOT / "analysis" / "eqsl-scook.html", ROOT / "analysis" / "eqsl-ncook.html"]

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            EQSL, CALL_RE,
            Path("/tmp/geonames-ck/CK.txt"),
            ROOT / "vendor" / "cty" / "e5-qth.json",
            HTML,
            city_alias=CITY_ALIAS,
        ) >= 0 else 1
    )
