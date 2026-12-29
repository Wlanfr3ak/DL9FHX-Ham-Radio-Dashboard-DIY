#!/usr/bin/env python3
"""Baut vendor/cty/br-qth.json aus der Anatel-Stationsliste (Brasilien).

Eingaben (gitignoriert/nicht im Repo):
- analysis/estacoes_licenciadas/Estacoes_Radioamador.csv — Anatel dados
  abertos (estacoes_licenciadas.zip), semikolon-CSV mit BOM:
  Indicativo, Municipio da Estacao, UF da Estacao, ...
- /tmp/geonames-br/BR.txt — Geonames-BR-dump

Matching: municipio+UF -> geonames-ort im passenden bundesstaat
(admin1-code = UF), pop-max gewinnt; pro call gewinnt estacao_001.
Ausgabe: {call: {"ort": ..., "plz": "", "lat": ..., "lon": ...}} — gitignoriert.

Aufruf: python3 scripts/build_br_qth.py [csv] [br-dump]
"""

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "br-qth.json"

# geonames-admin1-code je UF-kuerzel (BR-iso-3166-2 numerisch)
UF_ADMIN1 = {
    "AC": "01", "AL": "02", "AP": "03", "AM": "04", "BA": "05", "CE": "06",
    "DF": "07", "ES": "08", "GO": "29", "MA": "13", "MG": "15", "MS": "11",
    "MT": "14", "PA": "16", "PB": "17", "PE": "30", "PI": "20", "PR": "18",
    "RJ": "21", "RN": "22", "RO": "24", "RR": "25", "RS": "23", "SC": "26",
    "SE": "28", "SP": "27", "TO": "31",
}


def norm(s: str) -> str:
    s = s.strip().lower().replace("-", " ")
    return " ".join(
        "".join(c for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) != "Mn")
        for w in s.split()
    )


def load_places(path: Path) -> dict:
    """{(ortsname, admin1): (lat, lon, pop)} — nur bewohnte orte."""
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        adm1 = c[10]
        for nm in {norm(c[1]), norm(c[2])}:
            key = (nm, adm1)
            if nm and (key not in places or pop > places[key][2]):
                places[key] = (lat, lon, pop)
    return places


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        ROOT / "analysis/estacoes_licenciadas/Estacoes_Radioamador.csv"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-br/BR.txt")

    places = load_places(geo_path)
    out, miss = {}, 0
    with csv_path.open(encoding="utf-8-sig", errors="replace") as f:
        for rec in csv.DictReader(f, delimiter=";"):
            call = (rec.get("Indicativo") or "").strip().upper()
            mun = (rec.get("Município da Estação") or "").strip()
            uf = (rec.get("UF da Estação") or "").strip()
            est = (rec.get("Nome da Estação") or "")
            if not call or not mun or mun == "N/I":
                continue
            # mehrere stationen pro call: estacao_001 bevorzugen, sonst erste
            if call in out and not est.endswith("_001"):
                continue
            hit = places.get((norm(mun), UF_ADMIN1.get(uf, "")))
            if hit is None:
                miss += 1
                continue
            out[call] = {
                "ort": f"{mun}/{uf}", "plz": "",
                "lat": round(hit[0], 4), "lon": round(hit[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({miss} stationen ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
