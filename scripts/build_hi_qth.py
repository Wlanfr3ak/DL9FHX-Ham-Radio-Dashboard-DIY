#!/usr/bin/env python3
"""Baut vendor/cty/hi-qth.json aus dem SDRA-Verzeichnis (Dom. Republik).

Eingaben (gitignoriert/nicht im Repo):
- analysis/sdra-hi-calls.json — scrap von directorio.sdra.app
  ({provincia: {call: provincia}}; das verzeichnis liefert nur die
  PROVINCIA als ort — daher adm1-zentroid als koordinate)
- /tmp/geonames-do/DO.txt — geonames-DO-dump

Matching: provincia -> ADM1-eintrag (name/ascii/alternatenames,
artikel- und „provincia de"-praefixe werden normalisiert); inseln
(isla beata/saona) ueber sonderfaelle. Ausgabe: {call: {"ort": prov,
"plz": "", "lat": ..., "lon": ...}} — keine namen (Regel 9); gitignoriert.

Aufruf: python3 scripts/build_hi_qth.py [json] [do.txt]
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "hi-qth.json"

# sdra-provincia -> geonames-ADM1-name (sonderfaelle)
PROV_FIX = {
    "santodomingoeste": "Provincia de Santo Domingo",
    "santodomingonorte": "Provincia de Santo Domingo",
    "santodomingooeste": "Provincia de Santo Domingo",
    "mariatsanchez": "María Trinidad Sánchez",
    "hermanasmirabal": "Hermanas Mirabal",
    "distritonacional": "Distrito Nacional",
    # inseln: feste koordinaten (kein adm1)
    "islabeata": (17.5833, -71.2167),
    "islasaona": (18.15, -68.7),
}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def norm_loose(s: str) -> str:
    """norm + artikel/praefixe weg („provincia de la altagracia" -> „altagracia")."""
    return re.sub(r"^(provincia|provinciade|de|la|el|los|las|del)+", "", norm(s))


def load_adm1(path: Path) -> dict:
    """{norm/norm_loose(name|ascii|alternates): (lat, lon, name)} aus ADM1."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or c[7] != "ADM1":
            continue
        try:
            lat, lon = float(c[4]), float(c[5])
        except ValueError:
            continue
        names = {c[1], c[2]} | set(c[3].split(","))
        for nm in names:
            for key in {norm(nm), norm_loose(nm)}:
                if key and key not in out:
                    out[key] = (lat, lon, c[1])
    return out


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/sdra-hi-calls.json"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-do/DO.txt")

    adm1 = load_adm1(geo_path)
    data = json.loads(src.read_text(encoding="utf-8"))

    out, miss = {}, []
    for prov, calls in data.items():
        np = norm(prov)
        fix = PROV_FIX.get(np)
        if isinstance(fix, tuple):
            latlon = fix
        elif fix is not None:
            hit = adm1.get(norm(fix)) or adm1.get(norm_loose(fix))
            latlon = (hit[0], hit[1]) if hit else None
        else:
            hit = adm1.get(np) or adm1.get(norm_loose(prov))
            latlon = (hit[0], hit[1]) if hit else None
        if latlon is None:
            miss.append(prov)
            continue
        for call in calls:
            if not re.fullmatch(r"HI\d[A-Z]{1,4}", call):
                continue
            out[call] = {
                "ort": prov.title(), "plz": "",
                "lat": round(latlon[0], 4), "lon": round(latlon[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit provinz-koordinate -> {OUT}")
    print(f"(provincias ohne treffer: {miss})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
