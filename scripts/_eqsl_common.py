"""Gemeinsamer helfer fuer build_<xx>_qth.py-skripte auf eQSL-basis.

eQSL.cc laenderliste (CountryList.cfm?LimitCountry=...) liefert oeffentlich
sichtbare tabellen Callsign|Name|City|AuthGuar|Active — hier nur
call+city ausgewertet, name verworfen (Regel 9). abdeckung: eQSL-nutzer
des landes, max. 500 zeilen pro land — fuer kleine laender nahezu
vollstaendig, fuer grosse laender eine (dennoch nuetzliche) teilmenge.
"""

import html as _html
import json
import re
import sys
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path

EQSL_URL = "https://eqsl.cc/QSLCARD/CountryList.cfm?LimitCountry="
CELL_RE = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.S | re.I)
ROW_RE = re.compile(r"<tr[^>]*>(.*?)</tr>", re.S | re.I)
TAG_RE = re.compile(r"<[^>]*>")
# stoebertypische werte in der city-spalte
CITY_JUNK = {"", "unknown", "?", "-", "n/a", "none"}
# plz/zip-ahnliche stuecke der city-spalte abschneiden (vorn + hinten)
_TRAIL_NUM = re.compile(r"[\s,;]*(?:[A-Z]{0,2}-?\d{3,7}|\d{3,7}[A-Z]{0,2})\s*$")
_LEAD_NUM = re.compile(r"^\s*(?:[A-Z]{0,3}-?\d{3,7}|\d{3,7}[A-Z]{0,2})[\s,;.-]+")
# verwaltungs-beiworte, die am ortsnamen kleben (vorn + hinten)
_LEAD_ADM = re.compile(r"^(?:kab\.|kec\.|kota |pemkot |propinsi |prov\. )", re.I)
_TAIL_ADM = re.compile(r"\b(city|county|district|dist\.?|province|prov\.?|prefecture|oblast|municipality|wilaya|post\s*office|p\.?\s*o\.?\s*box)\.?\s*$", re.I)
# ", LV-" / ", FIN-" / ", NT" etc. — laenderkuerzel-zip-rest am ende
_TRAIL_ISO = re.compile(r",\s*[A-Z]{1,3}-?\s*$")
# plz mitten im string (z.b. "Psematismenos 7743 Larnaca")
_MID_NUM = re.compile(r"\s+\d{3,7}\s+")


def norm(s: str) -> str:
    """diakritikfrei, klein, nur alnum."""
    folded = "".join(
        c for c in unicodedata.normalize("NFD", s.strip().lower())
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9]", "", folded)


def load_places(path: Path) -> dict:
    """{ortsname-norm: (lat, lon, pop)} — name+asciiname+alternatenames, pop-max."""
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


def fetch_eqsl(country: str, dest: Path) -> Path:
    """laenderseite laden und nach analysis/ speichern (nur wenn nicht vorhanden)."""
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    url = EQSL_URL + urllib.parse.quote(country)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(urllib.request.urlopen(req, timeout=60).read())
    return dest


def parse_eqsl(path: Path, call_re: re.Pattern) -> list[tuple[str, str]]:
    """[(call, city-roh)] aus der eQSL-tabelle; doppelte calls: letzter."""
    txt = path.read_text(encoding="utf-8", errors="replace")
    seen: dict[str, str] = {}
    for row_html in ROW_RE.findall(txt):
        cells = [
            _html.unescape(TAG_RE.sub("", c)).replace("\xa0", " ").strip()
            for c in CELL_RE.findall(row_html)
        ]
        if len(cells) < 3:
            continue
        call = cells[0].upper().replace(" ", "")
        if not call_re.match(call):
            continue
        city = re.sub(r"\s+", " ", cells[2]).strip()
        seen[call] = city
    return sorted(seen.items())


def clean_city(city: str, country_tail: str = "") -> str:
    """plz-/landes-anhaengsel aus der city-spalte entfernen.

    country_tail: kleingeschriebener landesname, der als ", <land>"-
    anhaengsel entfernt wird ("" = nur feste sonderfaelle).
    """
    c = _LEAD_NUM.sub("", city)
    c = _TRAIL_ISO.sub("", c)
    c = _MID_NUM.sub(" ", c)
    c = _TRAIL_NUM.sub("", c).strip(" ,;")
    c = _LEAD_NUM.sub("", c).strip(" ,;")
    if country_tail:
        c = re.sub(rf"[\s,;]+{re.escape(country_tail)}\s*$", "", c,
                   flags=re.I).strip(" ,;")
    # "(stadtteil)"-anhaengsel, aber inhalt behalten wenn nichts uebrig
    c2 = re.sub(r"[\s]*\([^)]*\)\s*$", "", c).strip(" ,;")
    return c2 or c


def build(eqsl_country, call_re: re.Pattern, geo_path: Path,
          out_path: Path, html_path, city_alias: dict | None = None) -> int:
    """komplett-durchlauf: html->parse->geonames->json. liefert trefferzahl.

    eqsl_country/html_path duerfen listen sein (mehrere eQSL-laenderlisten
    in eine datei, z.b. WEST+EAST MALAYSIA).
    """
    if isinstance(eqsl_country, str):
        eqsl_country = [eqsl_country]
        html_path = [html_path]
    places = load_places(geo_path)
    rows: list[tuple[str, str]] = []
    for cname, hpath in zip(eqsl_country, html_path):
        fetch_eqsl(cname, hpath)
        for call, city_raw in parse_eqsl(hpath, call_re):
            rows.append((call, city_raw, cname.lower()))
    out, miss = {}, 0
    for call, city_raw, cname in rows:
        city = clean_city(city_raw, cname)
        if norm(city) in CITY_JUNK:
            miss += 1
            continue
        # kandidaten: ganz -> vor komma -> vor slash -> vor " - "
        cand = [city]
        for sep in (",", "/", " - ", " P.O.", " PO ", " -"):
            head = city.split(sep)[0].strip(" ,;")
            if head and head != city:
                cand.append(head)
        # varianten: verwaltungs-beiworte abschneiden (vorn + hinten)
        cand += [
            v for c in cand
            for v in (
                _TAIL_ADM.sub("", _LEAD_ADM.sub("", c)).strip(" ,;"),
                _TAIL_ADM.sub("", _TAIL_ADM.sub("", _LEAD_ADM.sub("", c))).strip(" ,;"),
            )
            if v
        ]
        hit = None
        for c in cand:
            key = (city_alias or {}).get(norm(c), norm(c))
            hit = places.get(key)
            if hit:
                city = c
                break
        if hit is None:
            miss += 1
            continue
        out[call] = {
            "ort": city, "plz": "",
            "lat": round(hit[0], 4), "lon": round(hit[1], 4),
        }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {out_path}")
    print(f"({miss} ohne city/geonames-treffer)")
    return len(out)


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent
