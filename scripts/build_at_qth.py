#!/usr/bin/env python3
"""Baut vendor/cty/at-qth.json aus der FMB-Rufzeichenliste (Oesterreich).

Eingaben (gitignoriert/nicht im Repo):
- analysis/fmb-at-rufzeichen.pdf — Rufzeichenliste oesterr. Amateurfunkstellen
  (fb.gv.at, Standort = PLZ+Ort oder Ort+PLZ; opt-out als '*-*-*')
- /tmp/geonames-at/AT.txt — Geonames-AT-dump (orte mit lat/lon)

Matching: 4-stellige PLZ aus der standort-spalte + ortsname -> geonames;
ortsname-match (pop-max) primaer, plz verfeinert ueber admin1/adm-naehe nicht
noetig (oesterr. ortsnamen sind meist eindeutig).
Ausgabe: {call: {"ort": ..., "plz": ..., "lat": ..., "lon": ...}} — gitignoriert.

Aufruf: python3 scripts/build_at_qth.py [pdf] [at-dump]
"""

import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "at-qth.json"

SPLIT_RE = re.compile(r"\s{2,}")
PLZ_RE = re.compile(r"\b(\d{4})\b")


def norm(s: str) -> str:
    """diakritikfrei-klein, bindestriche -> leerzeichen."""
    s = s.strip().lower().replace("-", " ")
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
        nms = {norm(c[1]), norm(c[2])} | {norm(a) for a in c[3].split(",")}
        for nm in nms:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def lookup(places: dict, ort: str):
    """exakter name, sonst eindeutiger praefix-treffer (spalten-abschnitte im pdf)."""
    n = norm(ort)
    if n in places:
        return places[n]
    if len(n) < 5:
        return None
    hits = [(nm, v) for nm, v in places.items() if nm.startswith(n + " ") or nm == n]
    if hits:
        return max(hits, key=lambda kv: kv[1][2])[1]
    return None


def main() -> int:
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/fmb-at-rufzeichen.pdf"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-at/AT.txt")

    places = load_places(geo_path)
    out, miss = {}, 0
    txt = subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"],
        capture_output=True, text=True, check=True,
    ).stdout
    for line in txt.splitlines():
        parts = SPLIT_RE.split(line.strip())
        if len(parts) < 4 or not re.match(r"^OE\d", parts[0].upper()):
            continue
        call = parts[0].upper()
        standort = parts[2]
        if "*-*" in standort:
            continue
        m = PLZ_RE.search(standort)
        plz = m.group(1) if m else ""
        ort = PLZ_RE.sub("", standort).strip()
        hit = lookup(places, ort) if ort else None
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
