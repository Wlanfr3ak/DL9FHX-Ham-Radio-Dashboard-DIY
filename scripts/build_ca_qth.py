#!/usr/bin/env python3
"""Baut vendor/cty/ca-qth.json aus der ISED-Amateurlizenzdatei (Kanada).

Eingaben (gitignoriert/nicht im Repo):
- analysis/ca-ised/amateur_delim.txt — aus amateur_delim.zip
  (apc-cap.ic.gc.ca, felder: callsign;first_name;surname;address_line;
  city;prov_cd;postal_code;qual_a..e;club_*)
- /tmp/geonames-ca/CA.txt — Geonames-CA-dump (orte mit lat/lon)
- /tmp/geonames-ca-zip/CA.txt — Geonames-PLZ-dump (FSA -> regionales zentrum)

Strategie: (prov_cd -> admin1) + city -> geonames-ort innerhalb der provinz.
stufen: 1) feature_class P (bewohnte orte: name + asciiname +
alternatenames), 2) S/PO (postnamen), L/AREA (eingemeindete ortschaften
wie Manotick/Falardeau) und T/ISL (inseln wie Salt Spring Island),
3) FSA-zentroid aus dem PLZ-dump (erste 3 stellen des postal_code),
4) provinzhauptstadt (PPLA der admin1).
namensvarianten: „ST"/„SAINT"-abkuerzungen, qualifier-schnitt
(„SAINT-HONORE-DE-CHICOUTIMI" -> „SAINT-HONORE", „LAC-KENOGAMI" -> „KENOGAMI").
Ausgabe: {call: {"ort": stadt, "plz": postal_code, "lat": ..., "lon": ...}} —
keine namen/strassen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_ca_qth.py [txt] [ca.txt] [ca-plz.txt]
"""

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ca-qth.json"

# prov_cd -> geonames admin1 (admin1CodesASCII.txt)
PROV2ADM = {
    "AB": "01", "BC": "02", "MB": "03", "NB": "04", "NL": "05",
    "NS": "07", "ON": "08", "PE": "09", "QC": "10", "SK": "11",
    "YT": "12", "NT": "13", "NU": "14",
}

# zweite stufe: postnamen, eingemeindete ortschaften, inseln
AUX_CODES = {"PO", "AREA", "ISL", "ISLS"}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_geo(path: Path):
    """-> ({(adm,ort): (lat,lon,pop)} p-orte,
    {(adm,ort): (lat,lon,0)} aux-orte,
    {adm: (lat,lon)} PPLA-hauptstadt)."""
    places: dict[tuple, tuple] = {}
    aux: dict[tuple, tuple] = {}
    cap: dict[str, tuple] = {}

    def put(table, adm, names, coord):
        for nm in names:
            key = (adm, nm)
            if nm and (key not in table or coord[2] > table[key][2]):
                table[key] = coord

    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18:
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        adm = c[10]
        if c[7] == "PPLA":
            cap[adm] = (lat, lon)
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        if c[6] == "P":
            put(places, adm, names, (lat, lon, pop))
        elif c[7] in AUX_CODES:
            put(aux, adm, names, (lat, lon, 0))
    return places, aux, cap


def load_fsa(path: Path) -> dict:
    """{fsa (3 stellen): (lat, lon)} — geonames-plz-dump, fsa-regionzentren."""
    out = {}
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 12 or c[0] != "CA":
            continue
        try:
            out[c[1].upper()] = (float(c[9]), float(c[10]))
        except (ValueError, IndexError):
            continue
    return out


_ABBR = (
    (r"\bST\b", "SAINT"), (r"\bSTE\b", "SAINTE"),
    (r"\bSAINT\b", "ST"), (r"\bSAINTE\b", "STE"),
    (r"\bMT\b", "MOUNT"), (r"\bMOUNT\b", "MT"),
)


def variants(city: str) -> list[str]:
    """lookup-schluessel: rohvarianten (abkuerzungen + qualifier-schnitt),
    dann norm(); reihenfolge = spezifischste zuerst."""
    raws = [city]
    for pat, rep in _ABBR:
        raws.append(re.sub(pat, rep, city, count=1, flags=re.I))
    more = []
    for r in list(raws):
        # angehaengte qualifier: „-DE-CHICOUTIMI", „D'ORFORD", „-SUR-MER"
        more.append(re.sub(r"[- ](?:de|du|des|d'|la|le|les|sur|en|aux|of|county)\b.*$", "", r, flags=re.I))
        # vorangestellte qualifier: „L'ILE-BIZARD", „CANTON TREMBLAY", „EAST ST PAUL"
        more.append(re.sub(r"^(?:l'|le |la |les |canton |parish of |east |west |north |south )", "", r, flags=re.I))
    out = []
    for r in raws + more:
        v = norm(r)
        if v and v not in out:
            out.append(v)
    return out


def main() -> int:
    txt_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/ca-ised/amateur_delim.txt"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-ca/CA.txt")
    zip_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/geonames-ca-zip/CA.txt")

    places, aux, cap = load_geo(geo_path)
    fsa = load_fsa(zip_path)

    out, n_aux, n_fsa, n_cap, miss = {}, 0, 0, 0, 0
    with txt_path.open(encoding="utf-8", errors="replace") as f:
        for rec in csv.DictReader(f, delimiter=";"):
            call = (rec.get("callsign") or "").strip().upper()
            if not call:
                continue
            city = (rec.get("city") or "").strip()
            prov = (rec.get("prov_cd") or "").strip().upper()
            plz = re.sub(r"\s+", "", (rec.get("postal_code") or "").strip().upper())
            adm = PROV2ADM.get(prov)
            coord = None
            if adm and city:
                vs = variants(city)
                coord = next((places[(adm, v)] for v in vs if (adm, v) in places), None)
                if coord is None:
                    coord = next((aux[(adm, v)] for v in vs if (adm, v) in aux), None)
                    if coord:
                        n_aux += 1
            if coord is None and plz[:3] in fsa:  # fsa-regionszentroid
                coord = (*fsa[plz[:3]], 0)
                n_fsa += 1
            if coord is None and adm and adm in cap:  # provinzhauptstadt
                coord = (*cap[adm], 0)
                n_cap += 1
            if coord is None:
                miss += 1
                continue
            out[call] = {
                "ort": (city or prov).title(), "plz": plz,
                "lat": round(coord[0], 4), "lon": round(coord[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_aux} aux-ort, {n_fsa} fsa-zentroid, {n_cap} provinz-hauptstadt; {miss} unlösbar)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
