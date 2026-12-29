#!/usr/bin/env python3
"""Baut vendor/cty/yv-qth.json aus dem CONATEL-Verzeichnis (Venezuela, XLS).

Eingaben (gitignoriert/nicht im Repo):
- analysis/conatel-yv-2015.xls — „Listado Radioaficionados Diciembre 2015"
  (conatel.gob.ve; spalten: Nº, OPERADOR, CEDULA, INDICATIVO (YV-1-XXX),
  ESTADO, ESTATUS, CIRCUITO, ...; zwei tabellen, gleiche fuehrende spalten)
- /tmp/geonames-ve/VE.txt — geonames-VE-dump

Konvertierung per xls2csv (catdoc) im skript. Quelle liefert nur den
BUNDESSTAAT -> adm1-zentroid als koordinate.
Ausgabe: {call: {"ort": estado, "plz": "", "lat": ..., "lon": ...}} —
keine namen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_yv_qth.py [xls] [ve.txt]
"""

import csv
import io
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "yv-qth.json"

ESTADO_FIX = {
    "dttocapital": "Distrito Capital",
    "distritocapital": "Distrito Capital",
    "nvaesparta": "Nueva Esparta",
    "nuevaesparta": "Nueva Esparta",
    "vargas": "La Guaira",
    "dependenciasfederales": "Dependencias Federales",
}

CALL_RE = re.compile(r"^([Y][VWY]|4M)-?([0-9])-?([A-Z]{1,4})$")


def norm(s: str) -> str:
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_adm1(path: Path) -> dict:
    """{norm(name|ascii|alternates minus 'estado '-praefix): (lat,lon,name)}."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or c[7] != "ADM1":
            continue
        try:
            lat, lon = float(c[4]), float(c[5])
        except ValueError:
            continue
        for nm in {c[1], c[2]} | set(c[3].split(",")):
            for v in {nm, re.sub(r"^estado\s+", "", nm.strip(), flags=re.I)}:
                k = norm(v)
                if k and k not in out:
                    out[k] = (lat, lon, c[1])
    return out


def main() -> int:
    xls = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/conatel-yv-2015.xls"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-ve/VE.txt")

    adm1 = load_adm1(geo_path)
    csvtxt = subprocess.run(
        ["xls2csv", "-x", "-s", "cp1252", "-d", "utf-8", str(xls)],
        capture_output=True, text=True, check=True,
    ).stdout

    out, miss = {}, []
    for row in csv.reader(io.StringIO(csvtxt)):
        if len(row) < 5:
            continue
        raw = row[3].strip().upper().replace("\n", " ").rstrip(".,")
        m = CALL_RE.match(raw) if len(row) > 3 else None
        if not m:
            # zweit-call in derselben zelle („YV-1-LBB YV-1-DMH")
            m2 = CALL_RE.search(raw)
            if not m2:
                continue
            m = m2
        call = m.group(1) + m.group(2) + m.group(3)
        estado = row[4].strip()
        k = ESTADO_FIX.get(norm(estado), estado)
        hit = adm1.get(norm(k))
        if hit is None:
            miss.append((call, estado))
            continue
        out[call] = {
            "ort": hit[2].replace("Estado ", ""), "plz": "",
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit bundesstaat-koordinate -> {OUT}")
    print(f"({len(miss)} ohne treffer)")
    for x in miss[:10]:
        print("   miss:", x)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
