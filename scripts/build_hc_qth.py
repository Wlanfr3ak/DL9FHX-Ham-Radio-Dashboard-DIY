#!/usr/bin/env python3
"""Baut vendor/cty/hc-qth.json aus dem ARCOTEL-Verzeichnis (Ecuador, XLSX).

Eingaben (gitignoriert/nicht im Repo):
- analysis/arcotel-radioaficionados.xlsx — „Listado_Radioaficionados"
  (arcotel.gob.ec, sheet2; spalten: NÚMERO;APELLIDOS Y NOMBRES;PROVINCIA;
  INDICATIVO;CATEGORÍA;...)
- /tmp/geonames-ec/EC.txt — Geonames-EC-dump (orte mit lat/lon)
- /tmp/admin1.txt — Geonames admin1CodesASCII (provincia -> EC.admin1)

WICHTIG: die quelle enthaelt NUR die provinz (keine stadt!) — koordinate
ist deshalb die provinzhauptstadt (PPLA der admin1), ortsfeld = provinzname.
Ausgabe: {call: {"ort": provinz, "plz": "", "lat": ..., "lon": ...}} —
keine namen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_hc_qth.py [xlsx] [ec.txt] [admin1.txt]
"""

import json
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "hc-qth.json"

_M = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_prov(path: Path) -> dict:
    """{norm(provincia): admin1-code} aus admin1CodesASCII (EC.*)."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 2 and c[0].startswith("EC."):
            nm = norm(re.sub(r"\s+Province$", "", c[1]))
            if nm:
                out[nm] = c[0][3:]
    return out


def load_capitals(path: Path) -> dict:
    """{admin1: (lat,lon,ortsname)} — provinzhauptstadt. PPLA gewinnt, aber
    landeshauptstaedte sind PPLC (Quito!) und selten nur PPLA2 vorhanden."""
    rank = {"PPLA": 0, "PPLC": 1, "PPLA2": 2}
    best: dict[str, tuple] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or c[7] not in rank:
            continue
        try:
            key = (rank[c[7]],)
            cur = best.get(c[10])
            if cur is None or key < cur[0]:
                best[c[10]] = (key, (float(c[4]), float(c[5]), c[1]))
        except ValueError:
            continue
    return {adm: v[1] for adm, v in best.items()}


def iter_rows(xlsx: Path, sheet: str):
    """xlsx (zip+xml, stdlib) -> zeilen als zellenliste."""
    z = zipfile.ZipFile(xlsx)
    ss = [
        "".join(t.text or "" for t in si.iter(_M + "t"))
        for si in ET.fromstring(z.read("xl/sharedStrings.xml"))
    ]
    for _, el in ET.iterparse(z.open(sheet), events=("end",)):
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


def main() -> int:
    xlsx_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/arcotel-radioaficionados.xlsx"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-ec/EC.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")

    prov = load_prov(adm_path)
    cap = load_capitals(geo_path)

    out, miss = {}, 0
    for row in iter_rows(xlsx_path, "xl/worksheets/sheet2.xml"):
        if len(row) < 4 or row[3].strip().upper() == "INDICATIVO":
            continue
        call = row[3].strip().upper()
        provincia = row[2].strip() if len(row) > 2 else ""
        if not call or not provincia:
            continue
        adm = prov.get(norm(provincia))
        hit = cap.get(adm) if adm else None
        if hit is None:
            miss += 1
            continue
        out[call] = {
            "ort": provincia.title(), "plz": "",
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit provinz-hauptstadt -> {OUT}")
    print(f"({miss} provinzen ohne admin1-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
