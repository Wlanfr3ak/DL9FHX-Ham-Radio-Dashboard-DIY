#!/usr/bin/env python3
"""Baut vendor/cty/xe-qth.json aus dem CRT/IFT-Radioaficionados-Register (Mexiko).

Eingaben (gitignoriert/nicht im Repo):
- analysis/crt-radioaficionados-mx.json — datensatz „Radioaficionados" von
  datos.gob.mx (CKAN-datastore des instituts; felder: expediente=call,
  delegacion_municipio, estado; nombre_operador ist gehasht, wird ignoriert)
- /tmp/geonames-mx/MX.txt — geonames-MX-dump
- /tmp/admin1.txt — geonames admin1CodesASCII (estado -> MX.admin1)

Matching: estado -> admin1; municipio -> ADM2-eintrag (name+alternatenames)
im selben bundesstaat, sonst PPL im selben bundesstaat (pop-max).
Ausgabe: {call: {"ort": ..., "plz": "", "lat": ..., "lon": ...}} — keine
namen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_xe_qth.py [json] [mx.txt] [admin1.txt]
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "xe-qth.json"


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


# estado-namen im register -> geonames-admin1-name (sonst norm-schluessel)
ESTADO_FIX = {
    "ciudaddemexico": "mexicocity",
    "coahuiladezaragoza": "coahuila",
    "michoacandeocampo": "michoacan",
    "veracruzdeignaciodelallave": "veracruz",
    "sindato": "",
}


def load_admin1(path: Path) -> dict:
    """{norm(admin1-name/ascii): MX-admin1-code}."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 3 and c[0].startswith("MX."):
            for nm in (norm(c[1]), norm(c[2])):
                if nm:
                    out[nm] = c[0][3:]
    return out


def load_geo(path: Path) -> tuple[dict, dict]:
    """(adm2, ppl) — schluessel (admin1, normname), pop-max gewinnt."""
    adm2: dict[tuple, tuple] = {}
    ppl: dict[tuple, tuple] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18:
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        names.discard("")
        if c[7] == "ADM2":
            for nm in names:
                key = (c[10], nm)
                if key not in adm2:
                    adm2[key] = (lat, lon, c[1])
        elif c[7].startswith("PPL"):
            for nm in names:
                key = (c[10], nm)
                cur = ppl.get(key)
                if cur is None or pop > cur[3]:
                    ppl[key] = (lat, lon, c[1], pop)
    return adm2, ppl


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/crt-radioaficionados-mx.json"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-mx/MX.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")

    admin1 = load_admin1(adm_path)
    adm2, ppl = load_geo(geo_path)

    out, miss = {}, []
    for rec in json.loads(src.read_text(encoding="utf-8")):
        call = re.sub(r"\s+", "", (rec.get("expediente") or "")).upper()
        if not re.fullmatch(r"(XE|XF)\d[A-Z]{1,3}", call):
            continue
        estado = ESTADO_FIX.get(norm(rec.get("estado") or ""), norm(rec.get("estado") or ""))
        adm1 = admin1.get(estado, "")
        muni = norm(rec.get("delegacion_municipio") or "")
        hit = None
        if adm1 and muni:
            a2 = adm2.get((adm1, muni))
            if a2 is not None:
                hit = (a2[0], a2[1], rec["delegacion_municipio"].strip())
            else:
                p = ppl.get((adm1, muni))
                if p is not None:
                    hit = (p[0], p[1], p[2])
        if hit is None:
            miss.append((call, rec.get("delegacion_municipio"), rec.get("estado")))
            continue
        out[call] = {
            "ort": hit[2], "plz": "",
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({len(miss)} ohne treffer)")
    for m in miss[:15]:
        print("   miss:", m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
