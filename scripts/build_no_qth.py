#!/usr/bin/env python3
"""Baut vendor/cty/no-qth.json aus dem NKOM-Kallesignal-Register (Norwegen).

Eingaben (gitignoriert/nicht im Repo):
- analysis/nkom-callsigns.csv — „Liste over norske kallesignaler" (nkom.no,
  CP865/Nordic-DOS!, felder: Kallesignal;Organisasjon;Fornavn;Etternavn;
  Adresse;Adresse_2;Postnr;Poststed;Land;Type;...)
- /tmp/geonames-no/NO.txt — Geonames-NO-dump (orte mit lat/lon)
- /tmp/geonames-sj/SJ.txt — Geonames-SJ-dump (Svalbard/Jan Mayen: JW/JX-orte
  wie BARENTSBURG/NY-ALESUND liegen unter ISO SJ, nicht NO)

Matching: poststed -> geonames-ort (name + asciiname + alternatenames,
hoechste bevoelkerung gewinnt). fuer fehlschlaege werden uebliche
poststed-varianten versucht: „KRISTIANSAND S" -> Kristiansand,
„BO I TELEMARK" -> Bø, „GAMLE FREDRIKSTAD" -> Fredrikstad.
Ausgabe: {call: {"ort": ..., "plz": postnr, "lat": ..., "lon": ...}} —
keine namen/strassen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_no_qth.py [csv] [no.txt] [sj.txt]
"""

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "no-qth.json"


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum — robust gegen schreibvarianten
    (NY-ÅLESUND vs. Ny-Ålesund)."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_places(path: Path, places: dict) -> int:
    """fuellt {ortsname: (lat, lon, pop)} — name + asciiname + alternates,
    pop-max gewinnt. nur feature_class P (bewohnte orte)."""
    n = 0
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or c[6] != "P":
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        n += 1
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        for nm in names:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return n


def variants(ort: str):
    """lookup-schluessel: exakt, dann uebliche poststed-zusaetze abstreifen."""
    yield norm(ort)
    for pat in (r"\s+[A-ZÆØÅ]$",      # „KRISTIANSAND S", „KRISTIANSUND N"
                r"\s+I\s+.*$",        # „BØ I TELEMARK" -> „BØ"
                r"^(?:GAMLE|NY)\s+"):  # „GAMLE FREDRIKSTAD" -> „FREDRIKSTAD"
        v = norm(re.sub(pat, "", ort))
        if v:
            yield v


def main() -> int:
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/nkom-callsigns.csv"
    no_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-no/NO.txt")
    sj_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/geonames-sj/SJ.txt")

    places: dict = {}
    n_no = load_places(no_path, places)
    n_sj = load_places(sj_path, places) if sj_path.exists() else 0

    out, miss = {}, 0
    with csv_path.open(encoding="cp865", errors="replace") as f:
        for rec in csv.DictReader(f, delimiter=";"):
            call = (rec.get("Kallesignal") or "").strip().upper()
            ort = (rec.get("Poststed") or "").strip()
            plz = (rec.get("Postnr") or "").strip()
            if not call or not ort:
                continue
            hit = next((places[v] for v in variants(ort) if v in places), None)
            if hit is None:
                miss += 1
                continue
            out[call] = {
                "ort": ort.title(), "plz": plz,
                "lat": round(hit[0], 4), "lon": round(hit[1], 4),
            }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_no} no-orte + {n_sj} sj-orte geladen; {miss} poststed ohne treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
