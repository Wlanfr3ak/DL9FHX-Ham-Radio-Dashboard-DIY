#!/usr/bin/env python3
"""Baut vendor/cty/ru-qth.json aus dem GRChZ-Lizenzsnapshot (Russland, 2020).

Eingaben (gitignoriert/nicht im Repo):
- analysis/grchc.xls — xls aus ruqrz.com/files/db_calls.zip (snapshot
  06/2020, spalten: Тип|Позывной|Категория|ФИО|Регион|QTH|dok.|daten;
  nur „Постоянный позывной"-zeilen)
- /tmp/geonames-ru/RU.txt + /tmp/geonames-ua/UA.txt — geonames-dumps
  (UA nur fuer krim/sewastopol-eintraege des registers)

Konvertierung via xls2csv (catdoc, cp1251). Matching: qth-stadt
(„Россия <region> <stadt>", typ-marker г./п./с./д. usw. werden
abgeworfen) -> geonames-ort innerhalb der admin1 des regionsfeldes;
fehlschlag -> landesweiter pop-max, dann region-hauptstadt (PPLA).
Zeilen ohne „Россия"-qth (spaltenversatz/ausland) -> hauptstadt.
Ausgabe: {call: {"ort": ..., "plz": "", "lat": ..., "lon": ...}} —
keine namen (Regel 9); die datei ist gitignoriert.
Stand der quelle: juni 2020 (snapshot, teils veraltet).

Aufruf: python3 scripts/build_ru_qth.py [xls] [ru.txt] [ua.txt]
"""

import csv
import io
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "vendor" / "cty" / "ru-qth.json"

# regionsfeld (1. token) -> geonames admin1 ("<cc>.<adm>")
REGION_ADM = {
    "Адыгея": "RU.01", "Алтай": "RU.03", "Алтайский": "RU.04",
    "Амурская": "RU.05", "Архангельская": "RU.06", "Астраханская": "RU.07",
    "Башкортостан": "RU.08", "Белгородская": "RU.09", "Брянская": "RU.10",
    "Бурятия": "RU.11", "Чеченская": "RU.12", "Челябинская": "RU.13",
    "Чукотский": "RU.15", "Чувашская": "RU.16", "Дагестан": "RU.17",
    "Ингушетия": "RU.19", "Иркутская": "RU.20", "Ивановская": "RU.21",
    "Кабардино-Балкарская": "RU.22", "Калининградская": "RU.23",
    "Калмыкия": "RU.24", "Калужская": "RU.25", "Камчатский": "RU.92",
    "Карачаево-Черкесская": "RU.27", "Карелия": "RU.28",
    "Кемеровская": "RU.29", "Хабаровский": "RU.30", "Хакасия": "RU.31",
    "Ханты-Мансийский": "RU.32", "Кировская": "RU.33", "Коми": "RU.34",
    "Костромская": "RU.37", "Краснодарский": "RU.38",
    "Курганская": "RU.40", "Курская": "RU.41", "Ленинградская": "RU.42",
    "Липецкая": "RU.43", "Магаданская": "RU.44", "Марий": "RU.45",
    "Мордовия": "RU.46", "Московская": "RU.47", "Москва": "RU.48",
    "Мурманская": "RU.49", "Ненецкий": "RU.50", "Нижегородская": "RU.51",
    "Новгородская": "RU.52", "Новосибирская": "RU.53", "Омская": "RU.54",
    "Оренбургская": "RU.55", "Орловская": "RU.56", "Пензенская": "RU.57",
    "Пермский": "RU.90", "Приморский": "RU.59", "Псковская": "RU.60",
    "Ростовская": "RU.61", "Рязанская": "RU.62", "Саха": "RU.63",
    "Сахалинская": "RU.64", "Самарская": "RU.65", "Санкт-Петербург": "RU.66",
    "Саратовская": "RU.67", "Северная": "RU.68", "Смоленская": "RU.69",
    "Ставропольский": "RU.70", "Свердловская": "RU.71",
    "Тамбовская": "RU.72", "Татарстан": "RU.73", "Томская": "RU.75",
    "Тульская": "RU.76", "Тверская": "RU.77", "Тюменская": "RU.78",
    "Тыва": "RU.79", "Удмуртская": "RU.80", "Ульяновская": "RU.81",
    "Владимирская": "RU.83", "Волгоградская": "RU.84",
    "Вологодская": "RU.85", "Воронежская": "RU.86",
    "Ямало-Ненецкий": "RU.87", "Ярославская": "RU.88",
    "Еврейская": "RU.89", "Забайкальский": "RU.93",
    "Красноярский": "RU.91",
    # krim-eintraege liegen geonames-seitig in der UA-datei
    "Крым": "UA.11", "Севастополь": "UA.20",
}

# region-typ- und ortstyp-marker (normalisiert)
DROP_NORM = {
    "обл", "обл.", "область", "край", "респ", "республика", "ао", "аобл",
    "автономный", "автономная", "округ", "югра", "г", "город", "–", "-",
}
CITY_MARK = {
    "г", "п", "пгт", "с", "д", "пос", "ст", "гор", "дер", "рабочий",
    "им", "село", "поселок", "станица", "сл", "х", "рп", "кп", "нп",
}


def norm(s: str) -> str:
    """klein, ё->е, nur buchstaben."""
    return re.sub(r"[^а-яa-z]", "", s.lower().replace("ё", "е"))


def load_geo(path: Path, cc: str, places: dict, anywhere: dict, cap: dict):
    for line in path.read_text(encoding="utf-8").splitlines():
        c = line.split("\t")
        if len(c) < 18:
            continue
        try:
            lat, lon, pop = float(c[4]), float(c[5]), int(c[14] or 0)
        except ValueError:
            continue
        adm = f"{cc}.{c[10]}"
        if c[7] == "PPLA":
            cap[adm] = (lat, lon)
        if c[6] != "P":
            continue
        names = {norm(c[1]), norm(c[2])}
        names.update(norm(a) for a in c[3].split(","))
        for nm in names:
            if not nm:
                continue
            key = (adm, nm)
            if key not in places or pop > places[key][2]:
                places[key] = (lat, lon, pop)
            if nm not in anywhere or pop > anywhere[nm][2]:
                anywhere[nm] = (lat, lon, pop)


def extract_city(qth: str, reg_tokens: set) -> str | None:
    """stadt-token aus „Россия <region-woerter> <typ> <stadt>"."""
    t = qth.strip()
    if not t.lower().startswith("россия"):
        return None
    toks = t[6:].strip(" .").split()
    i = 0
    while i < len(toks) and (norm(toks[i]) in reg_tokens or norm(toks[i]) in DROP_NORM):
        i += 1
    if i < len(toks) and norm(toks[i]) in CITY_MARK:  # „г."/„с." vor der stadt
        i += 1
    city = " ".join(toks[i:]).strip(" .,")
    return city or None


def main() -> int:
    xls = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "analysis/grchc.xls"
    ru_path = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp/geonames-ru/RU.txt")
    ua_path = Path(sys.argv[3]) if len(sys.argv) > 3 else Path("/tmp/geonames-ua/UA.txt")

    places: dict = {}
    anywhere: dict = {}
    cap: dict = {}
    load_geo(ru_path, "RU", places, anywhere, cap)
    load_geo(ua_path, "UA", places, anywhere, cap)

    raw = subprocess.run(
        ["xls2csv", "-x", str(xls), "-s", "cp1251", "-d", "utf-8"],
        capture_output=True, text=True, check=True,
    ).stdout

    out, n_cap, n_glob, miss = {}, 0, 0, 0
    for row in csv.reader(io.StringIO(raw)):
        if len(row) < 6 or "Постоянный" not in row[0]:
            continue
        call = row[1].strip().upper()
        if not re.match(r"^[A-Z]{1,2}\d", call):
            continue
        region, qth = row[4].strip(), row[5].strip()
        cc_adm = REGION_ADM.get(region.split()[0]) if region.split() else None
        reg_tokens = {norm(w) for w in region.split()}
        coord = None
        city = extract_city(qth, reg_tokens)
        if city:
            coord = places.get((cc_adm, norm(city))) if cc_adm else None
            if coord is None:
                coord = anywhere.get(norm(city))
                if coord:
                    n_glob += 1
        if coord is None and cc_adm and cc_adm in cap:  # region-hauptstadt
            coord = (*cap[cc_adm], 0)
            city = city or region.split()[0]
            n_cap += 1
        if coord is None:
            miss += 1
            continue
        out[call] = {
            "ort": city or "", "plz": "",
            "lat": round(coord[0], 4), "lon": round(coord[1], 4),
        }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(out)} calls mit koordinate -> {OUT}")
    print(f"({n_glob} globaler fallback; {n_cap} hauptstadt; {miss} unlösbar)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
