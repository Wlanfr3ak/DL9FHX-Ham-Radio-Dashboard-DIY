#!/usr/bin/env python3
"""Baut vendor/cty/yo-qth.json aus dem ANCOM-Callbook (Rumaenien, XLSX).

Eingaben (gitignoriert/nicht im Repo):
- analysis/ancom-callbook.xlsx — „Callbook" von ancom.ro
  (spalten: Sufixul;Indicativul;Titularul;Clasa;Localitatea;Județul;...)
- /tmp/geonames-ro/RO.txt — Geonames-RO-dump (orte mit lat/lon)
- /tmp/admin1.txt — Geonames admin1CodesASCII (județ -> RO.admin1)

Strategie: (județ -> admin1) + localitatea -> geonames-ort innerhalb des
județ (name + asciiname + alternatenames). fehlschlag -> județ-hauptstadt
(PPLA der admin1). zeilen mit „Date personale" haben keinen ort -> werden
uebersprungen.
Ausgabe: {call: {"ort": ..., "plz": "", "lat": ..., "lon": ...}} —
keine namen/adressen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_yo_qth.py [xlsx] [ro.txt] [admin1.txt]
"""

import json
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "yo-qth.json"

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
# admin1-sonderfaelle: callbook schreibt rumaeinisch, geonames englisch
JUD_ALIASES = {"bucuresti": "10", "bucharest": "10"}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_jud(path: Path) -> dict:
    """{norm(județ-name): admin1-code} aus admin1CodesASCII (RO.*)."""
    out = dict(JUD_ALIASES)
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 2 and c[0].startswith("RO."):
            for nm in (norm(c[1]), norm(re.sub(r"\s+County$", "", c[1]))):
                if nm:
                    out.setdefault(nm, c[0][3:])
    return out


def load_geo(path: Path):
    """-> ({(adm,ort): (lat,lon,pop)}, {adm: (lat,lon)} PPLA-hauptstadt)."""
    places: dict[tuple, tuple] = {}
    cap: dict[str, tuple] = {}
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
        if c[6] != "P":
            continue
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        for nm in names:
            key = (adm, nm)
            if nm and (key not in places or pop > places[key][2]):
                places[key] = (lat, lon, pop)
    return places, cap


def iter_rows(xlsx: Path):
    """xlsx (zip+xml, stdlib) -> zeilen als {spaltenname: wert}."""
    z = zipfile.ZipFile(xlsx)
    ss = [
        "".join(t.text or "" for t in si.iter(_M + "t"))
        for si in ET.fromstring(z.read("xl/sharedStrings.xml"))
    ]
    header = None
    for _, el in ET.iterparse(z.open("xl/worksheets/sheet1.xml"), events=("end",)):
        if el.tag != _M + "row":
            continue
        vals: dict[int, str] = {}
        for cell in el:
            ref = cell.get("r", "")
            col = ord(ref[0]) - 65 if ref else len(vals)
            v = cell.find(_M + "v")
            if cell.get("t") == "s" and v is not None:
                vals[col] = ss[int(v.text)]
            elif v is not None:
                vals[col] = v.text or ""
            else:
                isv = cell.find(_M + "is")
                vals[col] = (
                    "".join(t.text or "" for t in isv.iter(_M + "t")) if isv is not None else ""
                )
        row = [vals.get(i, "") for i in range(max(vals) + 1)] if vals else []
        if header is None:
            header = row
        else:
            yield {header[i]: row[i] for i in range(min(len(header), len(row)))}
        el.clear()


def main() -> int:
    xlsx_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/ancom-callbook.xlsx"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-ro/RO.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")

    jud = load_jud(adm_path)
    places, cap = load_geo(geo_path)

    out, n_cap, miss = {}, 0, 0
    for rec in iter_rows(xlsx_path):
        call = (rec.get("Indicativul") or "").strip().upper()
        loc = (rec.get("Localitatea") or "").strip()
        j = jud.get(norm(rec.get("Județul") or ""))
        if not call or not loc or loc == "Date personale":
            continue
        coord = places.get((j, norm(loc))) if j else None
        if coord is None and j and j in cap:  # județ-hauptstadt
            coord = (*cap[j], 0)
            n_cap += 1
        if coord is None:
            miss += 1
            continue
        out[call] = {
            "ort": loc, "plz": "",
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_cap} județ-hauptstadt-fallback; {miss} unlösbar)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
