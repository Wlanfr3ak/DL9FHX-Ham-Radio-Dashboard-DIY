#!/usr/bin/env python3
"""Baut vendor/cty/lu-qth.json aus dem ENACOM-Lizenzverzeichnis (Argentinien).

Eingaben (gitignoriert/nicht im Repo):
- analysis/enacom-radioaficionados.xlsx — „Radioaficionados" (enacom.gob.ar;
  spalten: Titular de la Licencia;Señal Distintiva;Categoría;Provincia;Localidad)
- /tmp/geonames-ar/AR.txt — Geonames-AR-dump (orte mit lat/lon)
- /tmp/admin1.txt — Geonames admin1CodesASCII (provincia -> AR.admin1)

Strategie: (provincia -> admin1) + localidad -> geonames-ort innerhalb der
provinz (name + asciiname + alternatenames; „GENERAL SAN MARTIN" o.ae.
bekommen ortsnamen-varianten). fehlschlag -> provinzhauptstadt
(PPLA, dann PPLC — Buenos Aires ist landeshauptstadt).
Ausgabe: {call: {"ort": localidad, "plz": "", "lat": ..., "lon": ...}} —
keine namen/strassen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_lu_qth.py [xlsx] [ar.txt] [admin1.txt]
"""

import json
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "lu-qth.json"

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

# sonderfaelle die das generische „provincia de"-stripping nicht abdeckt
PROV_ALIASES = {
    "ciudaddebuenosaires": "07",          # CABA (distrito federal)
    "caba": "07",
    "tierradelfuegoaeias": "23",          # „Tierra del Fuego A. e I.A.S."
    "tierradelfuegoantartidaeislasdelatlanticosur": "23",
}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_prov(path: Path) -> dict:
    """{norm(provincia): admin1-code} aus admin1CodesASCII (AR.*)."""
    out = dict(PROV_ALIASES)
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 2 and c[0].startswith("AR."):
            for nm in (norm(c[1]), norm(c[2] if len(c) > 2 else "")):
                if nm:
                    out.setdefault(nm, c[0][3:])
    return out


def prov_code(prov_map: dict, provincia: str) -> str | None:
    """provincia-freitext -> admin1: exakt, dann ohne fuehrendes
    „provincia/ciudad de"."""
    for cand in (
        norm(provincia),
        norm(re.sub(r"^(provincia|ciudad)\s+de\s+", "", provincia.strip(), flags=re.I)),
    ):
        if cand and cand in prov_map:
            return prov_map[cand]
    return None


def load_geo(path: Path):
    """-> ({(adm,ort): (lat,lon,pop)}, {adm: (lat,lon)} hauptstadt:
    PPLA vor PPLC (Buenos Aires!) vor PPLA2)."""
    places: dict[tuple, tuple] = {}
    best: dict[str, tuple] = {}
    rank = {"PPLA": 0, "PPLC": 1, "PPLA2": 2}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18:
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        adm = c[10]
        if c[7] in rank:
            cur = best.get(adm)
            if cur is None or rank[c[7]] < cur[0]:
                best[adm] = (rank[c[7]], (lat, lon))
        if c[6] != "P":
            continue
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        for nm in names:
            key = (adm, nm)
            if nm and (key not in places or pop > places[key][2]):
                places[key] = (lat, lon, pop)
    return places, {adm: v[1] for adm, v in best.items()}


def iter_rows(xlsx: Path):
    """xlsx (zip+xml, stdlib) -> zeilen als zellenliste."""
    z = zipfile.ZipFile(xlsx)
    ss = [
        "".join(t.text or "" for t in si.iter(_M + "t"))
        for si in ET.fromstring(z.read("xl/sharedStrings.xml"))
    ]
    for _, el in ET.iterparse(z.open("xl/worksheets/sheet1.xml"), events=("end",)):
        if el.tag != _M + "row":
            continue
        vals: dict[int, str] = {}
        for cell in el:
            ref = cell.get("r", "")
            ci = 0
            for ch in ref.rstrip("0123456789"):
                ci = ci * 26 + ord(ch) - 64
            ci -= 1
            v = cell.find(_M + "v")
            if cell.get("t") == "s" and v is not None:
                vals[ci] = ss[int(v.text)]
            elif v is not None:
                vals[ci] = v.text or ""
            else:
                isv = cell.find(_M + "is")
                vals[ci] = (
                    "".join(t.text or "" for t in isv.iter(_M + "t")) if isv is not None else ""
                )
        yield [vals.get(i, "") for i in range(max(vals) + 1)] if vals else []
        el.clear()


def variants(loc: str):
    """ortsnamen-varianten: roh + ohne fuehrende „GENERAL/SAN" o.ae.
    mehrgliedrige zusaetze."""
    yield norm(loc)
    for pat in (r"^(?:general|gral\.?|coronel|doctor|dr\.?|ingeniero|ing\.?|presidente)\s+",
                r"^(?:villa|barrio|colonia|paraje|estacion)\s+"):
        v = norm(re.sub(pat, "", loc, flags=re.I))
        if v:
            yield v


def main() -> int:
    xlsx_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/enacom-radioaficionados.xlsx"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-ar/AR.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")

    prov = load_prov(adm_path)
    places, cap = load_geo(geo_path)

    out, n_cap, miss = {}, 0, 0
    for row in iter_rows(xlsx_path):
        if len(row) < 5 or row[1].strip().upper() in ("SEÑAL DISTINTIVA", ""):
            continue
        call = row[1].strip().upper()
        localidad = row[4].strip()
        adm = prov_code(prov, row[3]) if len(row) > 3 else None
        coord = None
        if adm and localidad:
            for v in variants(localidad):
                if (adm, v) in places:
                    coord = places[(adm, v)]
                    break
        if coord is None and adm and adm in cap:  # provinzhauptstadt
            coord = (*cap[adm], 0)
            n_cap += 1
        if coord is None:
            miss += 1
            continue
        out[call] = {
            "ort": (localidad or row[3].strip()).title(), "plz": "",
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_cap} provinz-hauptstadt-fallback; {miss} unlösbar)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
