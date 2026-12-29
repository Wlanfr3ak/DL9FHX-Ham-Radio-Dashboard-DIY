#!/usr/bin/env python3
"""Baut vendor/cty/ea-qth.json aus der URE-Indicativos-Datei (Spanien).

Eingaben (gitignoriert/nicht im Repo):
- analysis/ure-ea-prov.txt — N1MM_EA_PROV.txt von concursos.ure.es
  (URE community call-history — KEIN offizielles Register! ~25k
  indicativo -> provinz-code aus contest-teilnahmen, stand 03/2021;
  zeilen: CALL,ISO-3166-2:ES-provinzcode,)
- /tmp/geonames-es/ES.txt — Geonames-ES-dump (orte mit lat/lon)
- /tmp/admin2.txt — Geonames admin2Codes (provincia -> ES.admin2)

Die URE-provinzcodes sind ISO-3166-2:ES — bis auf: OU=Ourense (geonames OR),
IB=Balearen (geonames PM), ML=Melilla (geonames ME). fremde/sonder-eintraege
(SMR, PA, ...) werden uebersprungen.
Koordinate = provinzhauptstadt (PPLA2, sonst PPLA/PPLC der admin2).
Ausgabe: {call: {"ort": provinz, "plz": "", "lat": ..., "lon": ...}} —
die datei ist gitignoriert (Regel 9).

Aufruf: python3 scripts/build_ea_qth.py [txt] [es.txt] [admin2.txt]
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ea-qth.json"

# URE-code -> geonames-admin2-suffix (abweichungen vom iso-code)
CODE_ALIASES = {"OU": "OR", "IB": "PM", "ML": "ME"}


def norm(s: str) -> str:
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_adm2(path: Path):
    """-> ({ure-code: (admin2, provinzname)}, …) aus admin2Codes ES.*.
    provinzname ohne „Provincia de"-prefix fuer das orts-feld."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 2 and c[0].startswith("ES."):
            suffix = c[0].split(".")[-1]
            name = re.sub(
                r"^(Prov[ií]ncia|Provincia|Province|Diputación)\s+(de|da|del|of)\s+",
                "", c[2] or c[1], flags=re.I,
            )
            out[suffix] = name
    # URE-codes auf admin2-suffixe abbilden (inkl. aliasse)
    return out


def load_capitals(path: Path) -> dict:
    """{admin2: (lat,lon)} — provinzhauptstadt: PPLA2 vor PPLA
    (gemeinschaftshauptstadt = meist auch provinzsitz) vor PPLC (Madrid)."""
    rank = {"PPLA2": 0, "PPLA": 1, "PPLC": 2}
    best: dict[str, tuple] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or c[7] not in rank:
            continue
        try:
            adm2 = c[11]
            cur = best.get(adm2)
            if cur is None or rank[c[7]] < cur[0]:
                best[adm2] = (rank[c[7]], (float(c[4]), float(c[5])))
        except ValueError:
            continue
    return {a: v[1] for a, v in best.items()}


def main() -> int:
    txt_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/ure-ea-prov.txt"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-es/ES.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin2.txt")

    adm2 = load_adm2(adm_path)
    cap = load_capitals(geo_path)

    out, miss = {}, 0
    for line in txt_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        if not line or line.startswith(("#", "!")):
            continue
        parts = line.split(",")
        if len(parts) < 2:
            continue
        call, code = parts[0].strip().upper(), parts[1].strip().upper()
        suffix = CODE_ALIASES.get(code, code)
        if not call or suffix not in adm2 or adm2.get(suffix) is None:
            miss += 1 if call and not call.startswith(("!", "#")) else 0
            continue
        coord = cap.get(suffix)
        if coord is None:
            miss += 1
            continue
        out[call] = {
            "ort": adm2[suffix], "plz": "",
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit provinz-hauptstadt -> {OUT}")
    print(f"({miss} eintraege ohne provinz-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
