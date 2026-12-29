#!/usr/bin/env python3
"""Baut vendor/cty/4x-qth.json aus der eQSL-Laenderliste ISRAEL (4X/4Z).

Quelle (gitignoriert/nicht im Repo):
- analysis/eqsl-israel.html — eqsl.cc/QSLCARD/CountryList.cfm?LimitCountry=ISRAEL
  (eQSL-nutzerliste: callsign|name|city|authguar|active; teilmenge der
  israelischen stationen, max. 500 zeilen. amtliches MoC-register ist
  nicht oeffentlich.)
- /tmp/geonames-il/IL.txt — Geonames-IL-dump

Matching: city (plz-anhaengsel entfernt) -> geonames-ort
(name+asciiname+alternatenames, pop-max). name wird NICHT uebernommen
(Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_4x_qth.py
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _eqsl_common as ec  # noqa: E402

ROOT = ec.repo_root()
CALL_RE = re.compile(r"^4[XZ]\d")

# haeufige schreibweisen/abweichungen -> geonames-name (norm-form)
CITY_ALIAS = {
    "hedera": "hadera", "hertzeliya": "herzliya", "herzeliya": "herzliya",
    "alfemenashe": "alfeimenashe", "batyamcity": "batyam",
    "kbialik": "qiryatbialik", "kiryatbialik": "qiryatbialik",
    "pethchtikva": "petahtiqwa", "petahtikva": "petahtiqwa",
    "telavivzahala": "telaviv", "xmas": "nazareth",
    "maayanbaruch": "ma`ayanbarukh", "bneyyehuda": "bneiyehuda",
}

if __name__ == "__main__":
    raise SystemExit(
        0 if ec.build(
            "ISRAEL", CALL_RE,
            Path("/tmp/geonames-il/IL.txt"),
            ROOT / "vendor" / "cty" / "4x-qth.json",
            ROOT / "analysis" / "eqsl-israel.html",
            city_alias=CITY_ALIAS,
        ) >= 0 else 1
    )
