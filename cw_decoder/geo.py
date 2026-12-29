"""Rufzeichen -> Land/Flagge/Entfernung.

Laedt vendor/cty/entities.json (oeffentliche Daten: AD1C cty.dat + ARRL-DXCC
ueber k0swe/dxcc-json, verschmolzen per scripts/build_geo.py) und ordnet
Rufzeichen per laengstem Prefix einem Entity zu. Entfernungen sind
Grosskreis-Kilometer zur Referenzkoordinate des Entities (typischerweise
Landesmitte) — grobe Orientierung, keine Punktmessung.

Der eigene Standort kommt NICHT aus dieser Datei, sondern als
Konfigurationsparameter (CLI/--qth-lat/--qth-lon oder .env), damit keine
Standortdaten im Repo landen.
"""

import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

# praktisches rufzeichen-muster: 1-2 buchstaben, 1-2 ziffern, 1-5 buchstaben
# (deckt u.a. A33AA, HS26DYM, RG0S, BG4LZR ab); optionaler /portable-teil
CALL_RE = re.compile(r"\b(?:[A-Z]{1,2}\d{1,2}[A-Z]{1,5}|\d[A-Z]{1,2}\d[A-Z]{1,5})(?:/[A-Z0-9]+)?\b")
# maidenhead-locator (RR73, QG62, ...) ist kein rufzeichen
GRID_RE = re.compile(r"^[A-Z]{2}\d{2}(?:[A-Z]{2})?$")

_cache: dict | None = None


def _load() -> dict:
    global _cache
    if _cache is not None:
        return _cache
    path = Path(__file__).resolve().parent.parent / "vendor" / "cty" / "entities.json"
    entities = json.loads(path.read_text(encoding="utf-8"))
    exact: dict[str, dict] = {}
    prefixes: list[tuple[str, dict]] = []
    for ent in entities:
        for call in ent.get("exact", []):
            exact[call] = ent
        for pref in ent.get("prefixes", []):
            prefixes.append((pref, ent))
    # laengster prefix zuerst: laengste-uebereinstimmung gewinnt
    prefixes.sort(key=lambda item: -len(item[0]))
    _cache = {"entities": entities, "exact": exact, "prefixes": prefixes}
    return _cache


def lookup_callsign(call: str) -> dict | None:
    """Entity fuer ein Rufzeichen oder None, wenn nicht zuordenbar."""
    data = _load()
    full = call.upper()
    base = full.split("/")[0]
    if full in data["exact"]:
        return data["exact"][full]
    if base in data["exact"]:
        return data["exact"][base]
    # portable-suffix im prefix-format (ZL2, KP4, 9M6) ist der gast-standort;
    # volle rufzeichen als suffix (9M6/LA7SI) sind dagegen der operator
    suffix = full.rsplit("/", 1)[-1]
    if "/" in full and re.match(r"^([A-Z]{1,2}\d[A-Z]?|\d[A-Z]{1,2}\d)$", suffix):
        if suffix in data["exact"]:
            return data["exact"][suffix]
        for pref, ent in data["prefixes"]:
            if suffix.startswith(pref):
                return ent
    for pref, ent in data["prefixes"]:
        if base.startswith(pref):
            return ent
    return None


def extract_callsigns(text: str) -> list[str]:
    """Rufzeichen-Kandidaten aus einem FT8-Telegramm (dedupliziert, ohne Locator)."""
    out = []
    for match in CALL_RE.finditer(text.upper()):
        token = match.group(0)
        base = token.split("/")[0]
        if GRID_RE.match(base) or len(base) < 4:
            continue
        if token not in out:
            out.append(token)
    return out


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


# --- optionaler QRZ-Lookup (on-demand, gecacht) --------------------------------
# aktiviert durch CW_QRZ_USER + CW_QRZ_PASS in .env (QRZ-XML-Abo noetig).
# ergebnisse landen in vendor/cty/qrz-cache.json (gitignoriert): einmal online,
# danach dauerhaft offline verfuegbar. ohne zugangsdaten komplett inaktiv.

_QRZ_CACHE_PATH = Path(__file__).resolve().parent.parent / "vendor" / "cty" / "qrz-cache.json"
_QRZ_API = "https://xmldata.qrz.com/xml/current/"
_QRZ_NEGATIVE_TTL = 7 * 86400  # nicht-gefundene calls nach 7 tagen erneut versuchen
_qrz_cache: dict | None = None
_qrz_key: str | None = None


def _qrz_enabled() -> bool:
    return bool(os.environ.get("CW_QRZ_USER") and os.environ.get("CW_QRZ_PASS"))


def _qrz_load_cache() -> dict:
    global _qrz_cache
    if _qrz_cache is None:
        try:
            _qrz_cache = json.loads(_QRZ_CACHE_PATH.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _qrz_cache = {}
    return _qrz_cache


def _qrz_save_cache() -> None:
    try:
        _QRZ_CACHE_PATH.write_text(
            json.dumps(_qrz_cache, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass


def _qrz_session_key() -> str | None:
    global _qrz_key
    if _qrz_key:
        return _qrz_key
    params = urllib.parse.urlencode({
        "username": os.environ["CW_QRZ_USER"],
        "password": os.environ["CW_QRZ_PASS"],
        "agent": "cw-decoder",
    })
    try:
        with urllib.request.urlopen(f"{_QRZ_API}?{params}", timeout=10) as r:
            root = ET.fromstring(r.read())
    except (OSError, ET.ParseError):
        return None
    _qrz_key = root.findtext(".//{*}Key")
    return _qrz_key


def _qrz_fetch(call: str) -> dict | None:
    key = _qrz_session_key()
    if not key:
        return None
    try:
        with urllib.request.urlopen(
            f"{_QRZ_API}?s={key};callsign={urllib.parse.quote(call)}", timeout=10
        ) as r:
            root = ET.fromstring(r.read())
    except (OSError, ET.ParseError):
        return None
    node = root.find(".//{*}Callsign")
    if node is None:
        if root.findtext(".//{*}Key") is None:  # session abgelaufen -> key verwerfen
            global _qrz_key
            _qrz_key = None
        return None
    try:
        return {
            "lat": float(node.findtext(".//{*}lat")),
            "lon": float(node.findtext(".//{*}lon")),
            "country": node.findtext(".//{*}country") or "",
        }
    except (TypeError, ValueError):
        return None


def qrz_station(call: str) -> dict | None:
    """QRZ-Position fuer ein Rufzeichen oder None (gecacht, nur bei Konfiguration)."""
    if not _qrz_enabled():
        return None
    # operator-segment waehlen: das teilstueck mit buchstaben NACH der ziffer
    # (KL5SE in KC4/KL5SE); prefix-artige seiten (ZL2, KP4) sind standorte
    parts = call.upper().split("/")
    base = next(
        (p for p in reversed(parts) if re.match(r"^[A-Z]{0,2}\d[A-Z]{2,}", p)),
        parts[0],
    )
    cache = _qrz_load_cache()
    hit = cache.get(base)
    if isinstance(hit, dict):
        return hit
    if hit and time.time() - hit < _QRZ_NEGATIVE_TTL:  # negativ-cache (timestamp)
        return None
    result = _qrz_fetch(base)
    cache[base] = result if result else int(time.time())
    _qrz_save_cache()
    return result


def _entity_by_name(name: str) -> dict | None:
    """QRZ-country-string auf unser entity-schema mappen (fuer flag/iso2)."""
    key = re.sub(r"[^a-z0-9]", "", name.lower())
    for ent in _load()["entities"]:
        if re.sub(r"[^a-z0-9]", "", ent["name"].lower()) == key:
            return ent
    return None


# --- lokale feinortung (offline, lokal erzeugte halter-ort-tabellen) -----------
# pro land eine gitignorierte tabelle call -> ort/plz-zentroid, jeweils
# erzeugt per scripts/build_<xx>_qth.py aus dem nationalen register
# (z.b. dl: BNetzA, zl: NZART, ce: SUBTEL, ok: callbookOK, ru: GRChZ).
# cty-exceptions gewinnen: DP1POL bleibt Antarktis, die halteradresse
# greift nur fuer den standard-fall des jeweiligen landes.

_LOCAL_QTH_FILES = {
    "Fed. Rep. of Germany": "dl-qth.json",
    "New Zealand": "zl-qth.json",
    "United States": "us-qth.json",
    "Japan": "ja-qth.json",
    "Poland": "pl-qth.json",
    "France": "fr-qth.json",
    "Norway": "no-qth.json",
    "Svalbard": "no-qth.json",
    "Jan Mayen": "no-qth.json",
    "Canada": "ca-qth.json",
    "Romania": "yo-qth.json",
    "Hungary": "ha-qth.json",
    "Ecuador": "hc-qth.json",
    "Argentina": "lu-qth.json",
    "Spain": "ea-qth.json",
    "Canary Islands": "ea-qth.json",
    "Balearic Is.": "ea-qth.json",
    "Ceuta & Melilla": "ea-qth.json",
    "Austria": "at-qth.json",
    "Brazil": "br-qth.json",
    "Chile": "ce-qth.json",
    "Easter Island": "ce-qth.json",
    "Juan Fernandez Islands": "ce-qth.json",
    "San Felix & San Ambrosio": "ce-qth.json",
    "Czech Republic": "ok-qth.json",
    "European Russia": "ru-qth.json",
    "Asiatic Russia": "ru-qth.json",
    "Kaliningrad": "ru-qth.json",
    "Serbia": "yu-qth.json",
    "Croatia": "9a-qth.json",
    "Taiwan": "bv-qth.json",
    "Indonesia": "yb-qth.json",
    "India": "vu-qth.json",
    "Asiatic Turkey": "ta-qth.json",
    "European Turkey": "ta-qth.json",
    "Israel": "4x-qth.json",
    "Hong Kong": "vr-qth.json",
    "Singapore": "9v-qth.json",
    "Sri Lanka": "4s-qth.json",
    "Jordan": "jy-qth.json",
    "Lebanon": "od-qth.json",
    "Cyprus": "5b-qth.json",
    "Georgia": "4l-qth.json",
    "Armenia": "ek-qth.json",
    "Azerbaijan": "4j-qth.json",
    "Mongolia": "jt-qth.json",
    "Philippines": "du-qth.json",
    "West Malaysia": "9m-qth.json",
    "East Malaysia": "9m-qth.json",
    "Fiji": "3d2-qth.json",
    "New Caledonia": "fk-qth.json",
    "Vanuatu": "yj-qth.json",
    "Samoa": "5w-qth.json",
    "Tonga": "a3-qth.json",
    "Papua New Guinea": "p2-qth.json",
    "North Cook Islands": "e5-qth.json",
    "South Cook Islands": "e5-qth.json",
    "Niue": "e6-qth.json",
    "French Polynesia": "fo-qth.json",
    "Marquesas Islands": "fo-qth.json",
    "Nepal": "9n-qth.json",
    "Bangladesh": "s2-qth.json",
    "Bhutan": "a5-qth.json",
    "Maldives": "8q-qth.json",
    "Kuwait": "9k-qth.json",
    "Bahrain": "a9-qth.json",
    "Qatar": "a7-qth.json",
    "United Arab Emirates": "a6-qth.json",
    "Oman": "a4-qth.json",
    "Saudi Arabia": "hz-qth.json",
    "Iceland": "tf-qth.json",
    "Ireland": "ei-qth.json",
    "Denmark": "oz-qth.json",
    "Greenland": "ox-qth.json",
    "Faroe Islands": "oy-qth.json",
    "Estonia": "es-qth.json",
    "Latvia": "yl-qth.json",
    "Slovak Republic": "om-qth.json",
    "North Macedonia": "z3-qth.json",
    "Bosnia-Herzegovina": "e7-qth.json",
    "Montenegro": "4o-qth.json",
    "Albania": "za-qth.json",
    "Moldova": "er-qth.json",
    "Republic of Kosovo": "z6-qth.json",
    "Malta": "9h-qth.json",
    "Luxembourg": "lx-qth.json",
    "Uzbekistan": "uk-qth.json",
    "Tajikistan": "ey-qth.json",
    "Mexico": "xe-qth.json",
    "Peru": "oa-qth.json",
    "Dominican Republic": "hi-qth.json",
    "Venezuela": "yv-qth.json",
}
_local_qth: dict | None = None
_region_tables: dict[str, dict] = {}

# regionen-regeln fuer laender mit systematischer call-geografie
# (committete tabellen, nur gebietsnamen/zentroide - keine personendaten):
#   modus "digit":  ziffer nach dem praefix  (ru: foederationskreis,
#                  by/ez/kr/cn: oblast/welayat/call-area)
#   modus "suffix": erster suffix-buchstabe (ua/kz: oblast, cx: departamento)
# das praefix-regex grenzt den gueltigkeitsbereich ein (z.b. keine
# EM-EO-sondercalls fuer die ukraine).
_REGION_RULES = {
    "European Russia": ("ru-regions.json", "digit", r"^[A-Z]{1,2}\d"),
    "Asiatic Russia": ("ru-regions.json", "digit", r"^[A-Z]{1,2}\d"),
    "Kaliningrad": ("ru-regions.json", "digit", r"^[A-Z]{1,2}\d"),
    "Ukraine": ("ua-regions.json", "suffix", r"^U[R-Z]\d"),
    "Kazakhstan": ("kz-regions.json", "suffix", r"^U[N-Q]\d"),
    "Uruguay": ("cx-regions.json", "suffix", r"^CX\d"),
    "Belarus": ("by-regions.json", "digit", r"^E[UVW]\d"),
    "Turkmenistan": ("ez-regions.json", "digit", r"^EZ\d"),
    "Republic of Korea": ("kr-regions.json", "digit", r"^(?:HL|DS|DT|D[7-9]|6[K-N])\d"),
    "China": ("cn-regions.json", "digit", r"^B[A-Z]\d"),
    "Taiwan": ("tw-regions.json", "digit", r"^B[M-X]\d"),
    "Indonesia": ("id-regions.json", "digit", r"^(?:Y[B-I]|[78][A-I])\d"),
    "Philippines": ("ph-regions.json", "digit", r"^(?:D[U-Z]|4[D-I])\d"),
    "Estonia": ("ee-regions.json", "digit", r"^ES\d"),
    "Panama": ("hp-regions.json", "digit", r"^(?:H[PO389]|3[EF])\d"),
    "Guatemala": ("tg-regions.json", "digit", r"^T[GD]\d"),
    "Honduras": ("hr-regions.json", "digit", r"^H[QR]\d"),
    "Paraguay": ("zp-regions.json", "digit", r"^ZP\d"),
    "Suriname": ("pz-regions.json", "digit", r"^PZ\d"),
    "Guyana": ("8r-regions.json", "digit", r"^8R\d"),
    "Cuba": ("co-regions.json", "digit", r"^(?:C[LOM]|T4)\d"),
    "Bolivia": ("cp-regions.json", "digit", r"^CP\d"),
    "Costa Rica": ("ti-regions.json", "digit", r"^T[EI]\d"),
    "Colombia": ("hk-regions.json", "digit", r"^(?:H[JK]|5[JK])\d"),
    "Dominican Republic": ("hi-regions.json", "digit", r"^HI\d"),
    "Venezuela": ("yv-regions.json", "digit", r"^(?:Y[V-Z]|4M)\d"),
    "Nicaragua": ("yn-regions.json", "digit", r"^(?:YN|H[67T])\d"),
    "El Salvador": ("ys-regions.json", "digit", r"^(?:YS|HU)\d"),
    "South Africa": ("zs-regions.json", "digit", r"^(?:Z[RS]|H5|S[48]|V9)\d"),
    "Tanzania": ("5h-regions.json", "digit", r"^5[HI]\d"),
    "Nigeria": ("5n-regions.json", "digit", r"^5[NO]\d"),
}
_REGION_CALL_RE = re.compile(r"^(?:[A-Z]{1,2}|\d[A-Z])(\d)([A-Z]?)")


def _region_table(fname: str) -> dict:
    if fname not in _region_tables:
        path = Path(__file__).resolve().parent.parent / "vendor" / "cty" / fname
        try:
            _region_tables[fname] = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            _region_tables[fname] = {}
    return _region_tables[fname]


def region_ref(call: str, entity: str) -> dict | None:
    """Grobe regions-koordinate aus dem call-schema des landes oder None."""
    rule = _REGION_RULES.get(entity)
    if not rule:
        return None
    fname, mode, pfx = rule
    base = call.split("/")[0].upper()
    if not re.match(pfx, base):
        return None
    m = _REGION_CALL_RE.match(base)
    if not m:
        return None
    key = m.group(1) if mode == "digit" else m.group(2)
    if not key:
        return None
    return _region_table(fname).get(key)


def _local_qth_load() -> dict:
    global _local_qth
    if _local_qth is None:
        _local_qth = {}
        base = Path(__file__).resolve().parent.parent / "vendor" / "cty"
        for entity, fname in _LOCAL_QTH_FILES.items():
            try:
                _local_qth[entity] = json.loads((base / fname).read_text(encoding="utf-8"))
            except (OSError, ValueError):
                _local_qth[entity] = {}
    return _local_qth


def local_qth(call: str, entity: str) -> dict | None:
    """halter-ort fuer calls des gegebenen entity-landes oder None."""
    return _local_qth_load().get(entity, {}).get(call.split("/")[0].upper())


def describe_stations(text: str, qth_lat: float | None, qth_lon: float | None) -> list[dict]:
    """Alle erkannten Stationen eines Telegramms mit Land, Flagge, Distanz."""
    stations = []
    for call in extract_callsigns(text):
        ent = lookup_callsign(call)
        qrz = qrz_station(call)
        dl = (local_qth(call, ent["name"]) or region_ref(call, ent["name"])) if ent else None
        if dl is None and ent is None:
            for entity in _LOCAL_QTH_FILES:
                dl = local_qth(call, entity)
                if dl:
                    ent = {"name": entity, "iso2": "", "flag": ""}
                    break
        # quellen-vorrang: qrz-echtes-qth > halter-ort > entity-referenzpunkt
        if qrz:
            if ent is None:
                ent = _entity_by_name(qrz["country"]) or {
                    "name": qrz["country"] or "?", "iso2": "", "flag": "",
                }
            ref = qrz
        elif dl:
            ref = dl
        elif ent is not None:
            ref = ent
        else:
            continue
        dist = None
        if qth_lat is not None and qth_lon is not None:
            dist = round(haversine_km(qth_lat, qth_lon, ref["lat"], ref["lon"]))
        stations.append({
            "call": call,
            "entity": ent["name"],
            "iso2": ent.get("iso2", ""),
            "flag": ent.get("flag", ""),
            "dist_km": dist,
            "lat": ref["lat"],
            "lon": ref["lon"],
        })
    return stations
