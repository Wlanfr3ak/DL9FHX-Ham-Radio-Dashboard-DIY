#!/usr/bin/env python3
"""Baut vendor/cty/ce-qth.json aus dem SUBTEL-Lizenzregister (Chile).

Eingaben (gitignoriert/nicht im Repo):
- analysis/subtel-cl-licencias.pdf — „LIC_VIGENTES_NOV_GRAL_SUP" von
  subtel.gob.cl (spalten: Licencia|Señal Distintiva|Nombre|Región|Comuna|
  Fecha; señal enthaelt teils ein leerzeichen: „CE4 KM" -> CE4KM)
- /tmp/geonames-cl/CL.txt — Geonames-CL-dump (orte mit lat/lon)
- /tmp/admin1.txt — Geonames admin1CodesASCII (región -> CL.admin1)

Matching: región -> admin1-code, comuna -> geonames-ort innerhalb der
region (name + asciiname + alternatenames, pop-max); fehlschlag ->
globaler pop-max-treffer, dann region-hauptstadt (PPLA).
Ausgabe: {call: {"ort": ..., "plz": "", "lat": ..., "lon": ...}} —
keine namen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_ce_qth.py [pdf] [cl.txt] [admin1.txt]
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ce-qth.json"

SPLIT_RE = re.compile(r"\s{2,}")
LIC_CALL_RE = re.compile(r"^\d+-[\dKk]\s+([A-Z]{2}\d\s?[A-Z]{0,3})")
DATE_RE = re.compile(r"^\d{2}/\d{2}/\d{4}$")

# región-schreibweisen im pdf -> geonames-admin1-code (CL.*)
REGION_ADM = {
    "tarapaca": "15", "antofagasta": "03", "atacama": "05",
    "coquimbo": "07", "valparaiso": "01", "metropolitana": "12",
    "ohiggins": "08", "libertador": "08", "maule": "11", "nuble": "18",
    "biobio": "06", "araucania": "04", "rios": "17", "lagos": "14",
    "aysen": "02", "magallanes": "10", "arica": "16",
}


# insel-comunas: geonames enthaelt gleichnamige festland-orte, deshalb
# harte referenzkoordinaten (rapa nui / archipielago juan fernandez)
COMUNA_OVERRIDE = {
    "isladepascua": (-27.1497, -109.4219),
    "juanfernandez": (-33.6407, -78.8410),
}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def region_code(region: str) -> str | None:
    n = norm(region)
    for key, code in REGION_ADM.items():
        if key in n:
            return code
    return None


def load_geo(path: Path):
    """-> ({(adm,ort): (lat,lon,pop)}, {ort: (lat,lon,pop)}, {adm: (lat,lon)})."""
    places: dict[tuple, tuple] = {}
    anywhere: dict[str, tuple] = {}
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
            if not nm:
                continue
            key = (adm, nm)
            if key not in places or pop > places[key][2]:
                places[key] = (lat, lon, pop)
            if nm not in anywhere or pop > anywhere[nm][2]:
                anywhere[nm] = (lat, lon, pop)
    return places, anywhere, cap


def main() -> int:
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/subtel-cl-licencias.pdf"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-cl/CL.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")
    _ = adm_path  # region->admin1 ist statisch oben geloest

    places, anywhere, cap = load_geo(geo_path)
    txt = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=True,
    ).stdout

    out, n_cap, n_glob, miss = {}, 0, 0, 0
    for line in txt.splitlines():
        parts = SPLIT_RE.split(line.strip())
        if len(parts) < 4 or not DATE_RE.match(parts[-1]):
            continue
        m = LIC_CALL_RE.match(parts[0])
        if not m:
            continue
        call = m.group(1).replace(" ", "").upper()
        region, comuna = parts[-3].strip(), parts[-2].strip()
        adm = region_code(region)
        coord = None
        ncom = norm(comuna)
        if ncom in COMUNA_OVERRIDE:
            coord = (*COMUNA_OVERRIDE[ncom], 0)
        if coord is None and adm:
            coord = places.get((adm, ncom))
        if coord is None:
            coord = anywhere.get(norm(comuna))
            if coord:
                n_glob += 1
        if coord is None and adm in cap:  # region-hauptstadt
            coord = (*cap[adm], 0)
            n_cap += 1
        if coord is None:
            miss += 1
            continue
        out[call] = {
            "ort": comuna, "plz": "",
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_glob} globaler fallback; {n_cap} hauptstadt-fallback; {miss} unlösbar)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
