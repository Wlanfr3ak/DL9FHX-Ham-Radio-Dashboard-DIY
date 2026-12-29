#!/usr/bin/env python3
"""Baut vendor/cty/zl-qth.json aus dem NZART Call Book (PDF).

Eingaben (beide gitignoriert, nicht im Repo):
- analysis/nzart-callbook.tsv — `pdftotext -tsv` des NZART Call Books
  (nzart.org.nz); liefert je wort exakte x/y-koordinaten
- /tmp/geonames-nz/NZ.txt — Geonames-PLZ-Tabelle (download.geonames.org)

Parsing: pro zeile (gleiche y-koordinate) liegen call, name und ort als
getrennte wortgruppen; die groesste x-luecke trennt name von ort.
Zeilen ohne callsign aber mit text in orts-x-bereich sind fortfuehrungen
eines umbrochenen eintrags. WITHHELD = keine ortsangabe.

Ausgabe: {call: {"ort": ..., "plz": ..., "lat": ..., "lon": ...}} — NUR
Rufzeichen, Ort und Ort/PLZ-Zentroid. Namen werden nicht gespeichert;
die Datei ist gitignoriert (Regel 9).

Aufruf: python3 scripts/build_zl_qth.py [tsv] [geonames-txt]
"""

import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "zl-qth.json"

CALL_WORD = re.compile(r"^(ZL\d[A-Z]{1,4}|ZK\d[A-Z]{1,3})$")
LOC_RE = re.compile(r"^([A-Z][A-Z0-9\s.'()&-]*?)\s*[,.]?\s*(\d{4})\s*$")
MIN_GAP_PT = 25.0   # name<->ort trennung (name/ort sind eigene spalten)
CONT_MIN_X = 150.0  # fortfuehrungszeilen: nur text ab orts-spalten-x


def extract_loc(loc_text: str) -> tuple[str, str] | None:
    if "WITHHELD" in loc_text.upper():
        return None
    m = LOC_RE.match(" ".join(loc_text.split()))
    if m:
        return " ".join(m.group(1).split()), m.group(2)
    return None


def parse_callbook(tsv_path: Path) -> dict:
    """-> {call: orts-text} aus den wort-koordinaten."""
    # worte sammeln: (page, gerundetes top) -> [(left, right, text)]
    rows: dict[tuple, list] = defaultdict(list)
    with tsv_path.open(encoding="utf-8") as f:
        for rec in csv.DictReader(f, delimiter="\t"):
            if rec["level"] != "5" or rec["text"].startswith("###"):
                continue
            left = float(rec["left"])
            right = left + float(rec["width"])
            top = round(float(rec["top"]) / 3) * 3  # kleine jitter zusammenfassen
            rows[(int(rec["page_num"]), top)].append((left, right, rec["text"]))

    entries: dict[str, str] = {}
    pending: dict[int, str] = {}  # spalten-anker-x -> call
    for (_page, _top), words in sorted(rows.items()):
        words.sort()
        calls = [(x, t) for x, _, t in words if CALL_WORD.match(t)]
        if not calls:
            if pending:
                cont = " ".join(t for x, _, t in words if x > CONT_MIN_X)
                if cont:
                    # zur spalte mit kleinstem abstand passen
                    anchor = min(pending, key=lambda a: abs(a - min(x for x, _, _ in words)))
                    entries[pending[anchor]] += " " + cont
            continue
        pending.clear()
        for i, (cx, call) in enumerate(calls):
            nxt = calls[i + 1][0] if i + 1 < len(calls) else float("inf")
            rest = [(l, r, t) for l, r, t in words if cx + 5 < l < nxt]
            if not rest:
                continue
            # groesste x-luecke trennt name von ort
            gaps = [(rest[j][0] - rest[j - 1][1], j) for j in range(1, len(rest))]
            gap, gi = max(gaps) if gaps else (0.0, len(rest))
            loc_words = rest[gi:] if gap >= MIN_GAP_PT else rest
            entries[call] = " ".join(t for _, _, t in loc_words)
            pending[cx] = call
    return entries


def load_geo(geo_path: Path) -> tuple[dict, dict]:
    """Geonames -> ({plz: (lat,lon)}, {ortsname: (lat,lon)}) als mittelwert."""
    plz_sums: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0])
    ort_sums: dict[str, list] = defaultdict(lambda: [0.0, 0.0, 0])
    for line in geo_path.read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) < 11 or cols[0] != "NZ":
            continue
        try:
            lat, lon = float(cols[9]), float(cols[10])
        except ValueError:
            continue
        for table, key in ((plz_sums, cols[1]), (ort_sums, " ".join(cols[2].upper().split()))):
            acc = table[key]
            acc[0] += lat
            acc[1] += lon
            acc[2] += 1
    avg = lambda s: (s[0] / s[2], s[1] / s[2])
    return ({k: avg(v) for k, v in plz_sums.items()},
            {k: avg(v) for k, v in ort_sums.items()})


def main() -> int:
    tsv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/nzart-callbook.tsv"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-nz/NZ.txt")

    entries = parse_callbook(tsv_path)
    plz_map, ort_map = load_geo(geo_path)

    out, no_loc, no_geo = {}, 0, 0
    for call, text in entries.items():
        loc = extract_loc(text)
        if loc is None:
            no_loc += 1
            continue
        ort, plz = loc
        coord = plz_map.get(plz) or ort_map.get(" ".join(ort.upper().split()))
        if coord is None:
            no_geo += 1
            continue
        out[call] = {
            "ort": ort, "plz": plz,
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({len(entries)} calls gefunden; {no_loc} ohne ort/withheld; {no_geo} ohne geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
