#!/usr/bin/env python3
"""Baut vendor/cty/vu-qth.json aus der "QTH India"-Liste (Indien VU/AT/AU).

Quelle (gitignoriert/nicht im Repo):
- analysis/vu-qth-india.htm — https://qsl.net/vu2jos/Call.India.htm
  ("QTH India — A Survey of Radio Amateurs in India operating on HF",
  zusammengestellt von Jose Jacob VU2JOS / NIAR; html-tabelle:
  callsign|handle|state|district|location). kein amtliches register,
  deckt nur aktive HF-stationen ab (~800), E&OE.
- /tmp/geonames-in/IN.txt — Geonames-IN-dump (orte mit lat/lon)
- /tmp/geonames-in/admin1.txt — admin1CodesASCII.txt (bundesstaat->code)

Matching: location -> geonames-ort (name+asciiname+alternatenames);
bei mehrdeutigkeit gewinnt eintrage im passenden bundesstaat (state ->
admin1-code), sonst pop-max. handle/name wird NICHT uebernommen
(Regel 9). die datei ist gitignoriert.

Aufruf: python3 scripts/build_vu_qth.py [htm] [in.txt] [admin1.txt]
"""

import html as html_mod
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "vu-qth.json"

CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S)
TAG_RE = re.compile(r"<[^>]*>")
CALL_RE = re.compile(r"^(?:VU|AT|AU|8T|8U|8V|8W|8X|8Y)\d")

# schreibweisen in der liste -> geonames-admin1-name
STATE_ALIAS = {
    "tamilnadu": "tamil nadu", "tamil nadu": "tamil nadu",
    "andhra pradesh": "andhra pradesh", "telengana": "telangana",
    "telangana": "telangana", "karnataka": "karnataka", "kerala": "kerala",
    "maharashtra": "maharashtra", "gujarat": "gujarat", "goa": "goa",
    "west bengal": "west bengal", "westbengal": "west bengal",
    "odisha": "odisha", "orissa": "odisha",
    "madhya pradesh": "madhya pradesh", "chhattisgarh": "chhattisgarh",
    "chhatisgarh": "chhattisgarh", "chattisgarh": "chhattisgarh",
    "uttar pradesh": "uttar pradesh", "uttarakhand": "uttarakhand",
    "uttaranchal": "uttarakhand", "bihar": "bihar", "jharkhand": "jharkhand",
    "rajasthan": "rajasthan", "punjab": "punjab", "haryana": "haryana",
    "himachal pradesh": "himachal pradesh",
    "jammu and kashmir": "jammu and kashmir", "jammu & kashmir": "jammu and kashmir",
    "assam": "assam", "meghalaya": "meghalaya", "tripura": "tripura",
    "manipur": "manipur", "mizoram": "mizoram", "nagaland": "nagaland",
    "arunachal pradesh": "arunachal pradesh", "sikkim": "sikkim",
    "delhi": "delhi", "new delhi": "delhi", "nct": "delhi",
    "puducherry": "puducherry", "pondicherry": "puducherry",
    "andaman and nicobar": "andaman and nicobar",
    "andaman & nicobar islands": "andaman and nicobar",
    "andaman": "andaman and nicobar", "lakshadweep": "lakshadweep",
    "chandigarh": "chandigarh", "ladakh": "ladakh",
    "dadra and nagar haveli": "dadra and nagar haveli and daman and diu",
    "dadra and nagar haveli and daman and diu": "dadra and nagar haveli and daman and diu",
    "daman and diu": "dadra and nagar haveli and daman and diu",
}


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_admin1(path: Path) -> dict:
    """{admin1-name-norm: code} fuer IN.*."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) >= 2 and c[0].startswith("IN."):
            out[norm(c[1])] = c[0].split(".", 1)[1]
    return out


def load_places(path: Path) -> dict:
    """{ortsname-norm: [(lat, lon, pop, admin1), ...]} — alle kandidaten."""
    places: dict[str, list] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18 or not c[7].startswith("PPL"):
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        rec = (lat, lon, pop, c[10])
        for nm in {norm(c[1]), norm(c[2])} | {norm(a) for a in c[3].split(",")}:
            if nm:
                places.setdefault(nm, []).append(rec)
    return places


def pick(cands: list, admin1: str | None) -> tuple:
    """kandidat waehlen: passender admin1 > pop-max."""
    if admin1:
        same = [c for c in cands if c[3] == admin1]
        if same:
            return max(same, key=lambda c: c[2])
    return max(cands, key=lambda c: c[2])


def main() -> int:
    htm_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/vu-qth-india.htm"
    geo_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-in/IN.txt")
    adm_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/geonames-in/admin1.txt")

    admin1_names = load_admin1(adm_path)
    places = load_places(geo_path)
    txt = htm_path.read_text(encoding="latin-1")

    out, miss = {}, 0
    for row_html in ROW_RE.findall(txt):
        cells = [html_mod.unescape(TAG_RE.sub("", c)).replace("\xa0", " ").strip()
                 for c in CELL_RE.findall(row_html)]
        if len(cells) < 5 or not CALL_RE.match(cells[0].upper()):
            continue
        call, state, district, loc = (
            cells[0].upper(), cells[2], cells[3], cells[4])
        loc = re.sub(r"\s+", " ", loc).split("(")[0].strip()
        if not loc:
            miss += 1
            continue
        cands = places.get(norm(loc))
        if not cands:
            miss += 1
            continue
        a1 = admin1_names.get(STATE_ALIAS.get(norm(state), norm(state)))
        lat, lon, _pop, _a = pick(cands, a1)
        out[call] = {
            "ort": loc, "plz": "",
            "lat": round(lat, 4), "lon": round(lon, 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({miss} ohne ort/geonames-treffer)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
