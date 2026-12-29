#!/usr/bin/env python3
"""Baut vendor/cty/tf-qth.json aus der IRA-DMR-Liste (Island TF).

Quelle (gitignoriert/nicht im Repo):
- analysis/ira-tf-dmr.html — ira.is "TF kallmerki sem sótt hafa um og
  fengið DMR skráningu" (Islenskir radíóamatörar; html-tabelle
  DMR ID|KALLMERKI|NAFN|PÓSTFANG|ATHS; póstfang = "<plz> <ort>").
  abdeckung: DMR-registrierte TF-stationen (teilmenge).
- /tmp/geonames-is/IS.txt — Geonames-IS-dump (orte mit lat/lon)

Matching: ort -> geonames-ort (name+asciiname+alternatenames, pop-max).
name wird NICHT uebernommen (Regel 9); die datei ist gitignoriert.

Aufruf: python3 scripts/build_tf_qth.py
"""

import html as html_mod
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "tf-qth.json"

CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]*>")
CALL_RE = re.compile(r"^TF\d")
PLZ_ORT_RE = re.compile(r"^(\d{3})\s+(.+?)\.?$")


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum (isl.: þ/ð/æ/ö)."""
    s = (s.strip().lower().replace("þ", "th").replace("ð", "d")
         .replace("æ", "ae").replace("ö", "o"))
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_places(path: Path) -> dict:
    places = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        for nm in {norm(c[1]), norm(c[2])} | {norm(a) for a in c[3].split(",")}:
            if nm and (nm not in places or pop > places[nm][2]):
                places[nm] = (lat, lon, pop)
    return places


def main() -> int:
    html_path = ROOT / "analysis" / "ira-tf-dmr.html"
    geo_path = Path("/tmp/geonames-is/IS.txt")

    places = load_places(geo_path)
    txt = html_path.read_text(encoding="utf-8")

    out, miss = {}, 0
    for row_html in ROW_RE.findall(txt):
        cells = [html_mod.unescape(TAG_RE.sub("", c)).strip()
                 for c in CELL_RE.findall(row_html)]
        if len(cells) < 4 or not CALL_RE.match(cells[1].upper()):
            continue
        call, postfang = cells[1].upper(), cells[3]
        m = PLZ_ORT_RE.match(postfang)
        if not m:
            miss += 1
            continue
        plz, ort = m.group(1), m.group(2).strip()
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
    print(f"({miss} ohne plz-ort/geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
