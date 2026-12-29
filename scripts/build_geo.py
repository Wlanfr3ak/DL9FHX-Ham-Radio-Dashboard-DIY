#!/usr/bin/env python3
"""Baut vendor/cty/entities.json aus zwei oeffentlichen Amateurfunk-Quellen:

- cty.dat (AD1C country-files): Prefix-Zuordnung, Referenzkoordinaten je Entity
- dxcc.json (k0swe/dxcc-json, ARRL DXCC-Liste): ISO-3166-Code + Unicode-Flagge

Das Ergebnis ist eine einzelne kompakte JSON, die der Decoder zur Laufzeit laedt:
Entity-Name, Kontinent, Referenz-Lat/Lon, ISO2, Flagge, Prefixliste, exakte
Rufzeichen. Keine Standortdaten des Operators enthalten — nur oeffentliche
Funk-Landesdaten.

Aufruf: python3 scripts/build_geo.py <cty.dat> <dxcc.json>
"""

import json
import re
import sys
from pathlib import Path

# manuelle aliases: cty-name (normalisiert) -> dxcc-name (normalisiert)
# cty.dat ist contest-orientiert und nennt einige gebiete anders als die dxcc-liste
ALIASES = {
    "sovmilorderofmalta": "sovereignmilitaryorderofmalta",
    "unitedstates": "unitedstatesofamerica",
    "fedrepofgermany": "germany",
    "republicofkorea": "southkorea",
    "vaticancity": "vatican",
    "trinidadtobago": "trinidadandtobago",
    "kingdomofeswatini": "eswatini",
    "demrepofcongo": "democraticrepublicofcongo",
    "bouvet": "bouvetisland",
    "ogasawara": "ogasawaraislands",
    # cty-contest-gebiete, die im dxcc zum mutterland gehoeren
    "sicily": "italy",
    "africanitaly": "italy",
    "shetlandislands": "scotland",
    "juanfernandezislands": "chile",
    "galapagosislands": "ecuador",
    "madeiraislands": "portugal",
    "caboverde": "capeverde",
    "slovakrepublic": "slovakia",
    "dprkorea": "democraticpeoplesrepublicofkorea",
    "curacao": "curaao",
    "stlucia": "saintlucia",
    "stvincent": "saintvincent",
    "stbarthelemy": "saintbarthelemy",
    "stmartin": "saintmartin",
    "reunionisland": "reunion",
    "alandislands": "landislands",
    "westernkiribati": "kiribati",
    "sanandresprovidencia": "sanandrsprovidencia",
}

# fuellwoerter fuer die zweite, groesszuegigere matching-runde
FILLER = re.compile(r"(islands?|is|republic|of|the|fed|rep|kingdom|dem|democratic|city|and|st|intl|ctr|hq|united)")


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def norm_loose(name: str) -> str:
    return FILLER.sub("", norm(name))


def parse_cty(path: str) -> list[dict]:
    raw = Path(path).read_text(encoding="utf-8")
    entities = []
    for chunk in raw.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        head, _, prefline = chunk.partition("\n")
        parts = [p.strip() for p in head.split(":")]
        if len(parts) < 8:
            continue
        prefixes, exact = [], []
        for token in re.split(r"[,\s]+", (parts[7] + " " + prefline).strip()):
            if not token:
                continue
            if token.startswith("="):
                # zonen-override-annotationen auch bei exakten rufzeichen
                # abschneiden: =DP1POL(38)[67] -> DP1POL
                exact.append(re.sub(r"\(.*?\)|\[.*?\]", "", token[1:]))
                continue
            # zonen-override-annotationen abschneiden: K(4)[8] -> K
            token = re.sub(r"\(.*?\)|\[.*?\]", "", token)
            if token:
                prefixes.append(token)
        entities.append({
            "name": parts[0],
            "continent": parts[3],
            "lat": float(parts[4]),
            "lon": -float(parts[5]),  # cty.dat zaehlt west positiv
            "prefixes": prefixes,
            "exact": exact,
        })
    return entities


def main() -> int:
    cty_path, dxcc_path = sys.argv[1], sys.argv[2]
    entities = parse_cty(cty_path)
    dxcc = [e for e in json.loads(Path(dxcc_path).read_text(encoding="utf-8"))["dxcc"] if not e["deleted"]]
    by_norm = {norm(e["name"]): e for e in dxcc}
    by_loose = {norm_loose(e["name"]): e for e in dxcc}

    matched = missed = 0
    out = []
    for ent in entities:
        key = norm(ent["name"])
        dx = by_norm.get(key)
        if dx is None and key in ALIASES:
            dx = by_norm.get(ALIASES[key])
        if dx is None:
            dx = by_loose.get(norm_loose(ent["name"]))
        if dx is not None:
            ent["iso2"] = dx["countryCode"]
            ent["flag"] = dx["flag"]
            matched += 1
        else:
            ent["iso2"] = ""
            ent["flag"] = ""
            missed += 1
        out.append(ent)

    target = Path(__file__).resolve().parent.parent / "vendor" / "cty" / "entities.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} entities -> {target}  (iso/flagge: {matched} zugeordnet, {missed} ohne)")
    if missed:
        print("ohne zuordnung:", [e["name"] for e in out if not e["iso2"]][:30])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
