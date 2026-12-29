#!/usr/bin/env python3
"""Baut vendor/cty/oa-qth.json aus der MTC-Liste „Radioaficionados con
Autorizacion Vigente" (Peru, PDF).

Eingaben (gitignoriert/nicht im Repo):
- analysis/mtc-radioaficionados-oa.pdf — relacion vom gob.pe-cdn
  (spalten: Nº, Indicativo, Nombre, Categoria, Tipo, Distrito, Provincia,
  Departamento, Licencia, Resolucion, Vencimiento)
- /tmp/geonames-pe/PE.txt — geonames-PE-dump
- /tmp/admin1.txt — geonames admin1CodesASCII (departamento -> PE.admin1)

Matching: departamento -> admin1; distrito -> ADM3-eintrag im selben
departamento (name+alternatenames), sonst PPL im departamento (pop-max),
sonst provincia (ADM2) als grobe naeherung. „LIMA" deckt PE.LMA + PE.15 ab.
Ausgabe: {call: {"ort": distrito, "plz": "", "lat": ..., "lon": ...}} —
keine namen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_oa_qth.py [pdf] [pe.txt] [admin1.txt]
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "oa-qth.json"

ROW_RE = re.compile(
    r"^\s*\d+\s+(O[AC]\d)-([A-Z]{1,4})\s+.*?\s+"
    r"(?:Novicio|Intermedio|Superior)\s+(?:Instalador/Operador|Operador)\s+"
    r"(.+?)\s{2,}(.+?)\s{2,}(.+?)\s{2,}LIC"
)

# departamento (register) -> kandidaten-admin1-codes (aus admin1CodesASCII)
ADMIN1_FIX = {
    "lima": ["LMA", "15"],
    "cusco": ["08"],
    "cuzco": ["08"],
}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_admin1(path: Path) -> dict:
    """{norm(departamento): [admin1-codes]} — „department/region/province"
    im geonames-namen werden fuer den schluessel abgeschnitten."""
    out: dict[str, list[str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 3 and c[0].startswith("PE."):
            for raw in (c[1], c[2]):
                nm = norm(re.sub(r"\s+(department|region|province|provincia)\s*$", "", raw, flags=re.IGNORECASE))
                if nm:
                    out.setdefault(nm, [])
                    if c[0][3:] not in out[nm]:
                        out[nm].append(c[0][3:])
    return out


def load_geo(path: Path) -> tuple[dict, dict, dict]:
    """(adm3, adm2, ppl) — schluessel (admin1, normname)."""
    adm3: dict[tuple, tuple] = {}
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
        key_names = names
        if c[7] == "ADM3":
            for nm in key_names:
                adm3.setdefault((c[10], nm), (lat, lon, c[1]))
        elif c[7] == "ADM2":
            for nm in key_names:
                adm2.setdefault((c[10], nm), (lat, lon, c[1]))
        elif c[7].startswith("PPL"):
            for nm in key_names:
                cur = ppl.get((c[10], nm))
                if cur is None or pop > cur[3]:
                    ppl[(c[10], nm)] = (lat, lon, c[1], pop)
    return adm3, adm2, ppl


def main() -> int:
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/mtc-radioaficionados-oa.pdf"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-pe/PE.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/admin1.txt")

    admin1 = load_admin1(adm_path)
    adm3, adm2, ppl = load_geo(geo_path)

    txt = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=True,
    ).stdout

    out, miss = {}, []
    for line in txt.splitlines():
        m = ROW_RE.match(line)
        if not m:
            continue
        call = (m.group(1) + m.group(2)).upper()
        distrito, provincia, depto = m.group(3), m.group(4), m.group(5)
        cands = ADMIN1_FIX.get(norm(depto)) or admin1.get(norm(depto), [])
        # pdf-layout zieht gelegentlich distrito+provincia in ein feld
        ndist, nprov = norm(distrito), norm(provincia)
        if nprov and ndist.endswith(nprov) and len(ndist) > len(nprov):
            distrito = distrito[: -len(provincia)].strip()
            ndist = norm(distrito)
        hit = None
        for a1 in cands:
            for idx in (adm3, ppl, adm2):
                h = idx.get((a1, ndist))
                if h is not None:
                    hit = (h[0], h[1], distrito.strip())
                    break
            if hit:
                break
        if hit is None:
            # fallback: provincia (ADM2) im departamento
            for a1 in cands:
                h = adm2.get((a1, norm(provincia)))
                if h is not None:
                    hit = (h[0], h[1], distrito.strip())
                    break
        if hit is None:
            # letzte rettung: distrito national per adm3/ppl suchen
            # (depto/provincia im pdf gelegentlich verschoben/leer)
            h = next((v for (a1, nm), v in adm3.items() if nm == ndist), None)
            if h is None:
                cands2 = [v for (a1, nm), v in ppl.items() if nm == ndist]
                h = max(cands2, key=lambda v: v[3]) if cands2 else None
            if h is not None:
                hit = (h[0], h[1], distrito.strip())
        if hit is None:
            miss.append((call, distrito, provincia, depto))
            continue
        out[call] = {
            "ort": hit[2], "plz": "",
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({len(miss)} ohne treffer)")
    for x in miss[:15]:
        print("   miss:", x)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
