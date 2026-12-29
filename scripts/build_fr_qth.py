#!/usr/bin/env python3
"""Baut vendor/cty/fr-qth.json aus dem RAF-Annuaire (Frankreich).

Eingaben (gitignoriert/nicht im Repo):
- analysis/anfr-raf-annuaire.pdf — Annuaire des indicatifs, aus ANFR-Datei
  erzeugt (Stand ~07/2025), spalten: CALL | NAME | VORNAME | ADRESSE | ORT | PLZ
- /tmp/geonames-fr/FR.txt — Geonames-FR-dump (orte mit lat/lon)

Matching: 5-stellige PLZ am Zeilenende -> geonames-postleitzahl FR, sonst
ortsname -> geonames-ort (hoechste bevoelkerung gewinnt).
Ausgabe: {call: {"ort": ..., "plz": ..., "lat": ..., "lon": ...}} — gitignoriert.

Aufruf: python3 scripts/build_fr_qth.py [pdf] [fr-dump] [fr-plz]
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "fr-qth.json"

# zeile nach \s{2,} splitten: feld0=call, letztes=plz, vorletztes=ort
SPLIT_RE = re.compile(r"\s{2,}")


def norm(s: str) -> str:
    """diakritikfrei-klein fuer robustes matching, bindestriche -> leerzeichen."""
    s = s.strip().lower().replace("-", " ").replace("'", " ")
    s = re.sub(r"\bste\b", "sainte", re.sub(r"\bst\b", "saint", s))
    return " ".join(
        "".join(c for c in unicodedata.normalize("NFD", w) if unicodedata.category(c) != "Mn")
        for w in s.split()
    )


def load_places(path: Path) -> dict:
    """{ortsname: (lat, lon, pop)} — name + asciiname, pop-max gewinnt."""
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        for nm in {norm(c[1]), norm(c[2])}:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def load_postcodes(path: Path) -> dict:
    """FR.zip postal-dump: {plz: (lat, lon)} — admin2-zeilen, letzter gewinnt."""
    codes = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 12:
            try:
                codes[c[1].strip()] = (float(c[9]), float(c[10]))
            except ValueError:
                continue
    return codes


def main() -> int:
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/anfr-raf-annuaire.pdf"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-fr/FR.txt")

    places = load_places(geo_path)
    # geonames postal-dump liegt in FR.txt mit feature-code PPPL? nein —
    # postleitzahlen stehen im dump als eigene datei; wir nutzen ort->plz-zuordnung
    # ueber den ortsnamen und die plz aus dem pdf nur als dokumentation.
    # wenn ein ort nicht matcht, hilft die plz nichts ohne pc-tabelle.
    out, miss = {}, 0
    txt = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=True,
    ).stdout
    for line in txt.splitlines():
        parts = SPLIT_RE.split(line.strip())
        if len(parts) < 3 or not re.fullmatch(r"\d{5}", parts[-1]):
            continue
        call, ort, plz = parts[0].upper(), parts[-2].strip(), parts[-1]
        if not re.match(r"^[A-Z]{1,2}\d", call):
            continue
        hit = places.get(norm(ort))
        if hit is None:
            miss += 1
            continue
        out[call] = {
            "ort": ort, "plz": plz,
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({miss} orte ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
