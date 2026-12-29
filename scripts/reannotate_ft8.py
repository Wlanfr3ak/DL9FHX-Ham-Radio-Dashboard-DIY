#!/usr/bin/env python3
"""Annotiert decoded/ft8-log-*.txt rückwirkend mit aktueller Ortsdatenbank neu.

Die ft8-logs backen die geo-annotation beim dekodieren ein — nach
datenbank-updates (neue laender-tabellen, bessere quellen) bleiben alte
eintraege veraltet. dieses skript loest die stations je zeile neu auf und
schreibt den [...]-suffix neu; der telegrammtext selbst bleibt unangetastet.

Aufruf: python3 scripts/reannotate_ft8.py [log ...]  (default: alle
decoded/ft8-log-*.txt); --dry zeigt nur aenderungsstatistik.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cw_decoder.geo import describe_stations  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent

# HH:MM:SS  ±snr dB  dt ±x.xx  freq Hz  <text>   [annotation]
LINE_RE = re.compile(
    r"^(\d\d:\d\d:\d\d\s+[+-]?\d+\.\d dB\s+dt [+-]\d+\.\d+\s+\d+ Hz\s+)"
    r"(.*?)\s{3}\[[^\]]*\]\s*$"
)
LINE_NOGEO_RE = re.compile(
    r"^(\d\d:\d\d:\d\d\s+[+-]?\d+\.\d dB\s+dt [+-]\d+\.\d+\s+\d+ Hz\s+)(\S.*?)\s*$"
)


def annotate(text: str, qth_lat, qth_lon) -> str:
    stations = describe_stations(text, qth_lat, qth_lon)
    geo = "  ".join(
        f"{st['flag']}{st['entity']}"
        + (f" {st['dist_km']} km" if st["dist_km"] is not None else "")
        for st in stations
    )
    return f"   [{geo}]" if geo else ""


def main() -> int:
    import os
    qth_lat = float(os.environ.get("CW_QTH_LAT", "0"))
    qth_lon = float(os.environ.get("CW_QTH_LON", "0"))
    if not qth_lat and not qth_lon:
        # .env lesen (gitignoriert, enthält den operator-standort)
        env = ROOT / ".env"
        if env.exists():
            for line in env.read_text().splitlines():
                if line.startswith("CW_QTH_LAT="):
                    qth_lat = float(line.split("=", 1)[1])
                elif line.startswith("CW_QTH_LON="):
                    qth_lon = float(line.split("=", 1)[1])
    qth = (qth_lat or None, qth_lon or None)

    dry = "--dry" in sys.argv
    files = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not files:
        files = sorted(str(p) for p in (ROOT / "decoded").glob("ft8-log-*.txt"))

    total_lines, total_changed = 0, 0
    for fname in files:
        path = Path(fname)
        if not path.exists():
            continue
        changed = 0
        out_lines = []
        for line in path.read_text(encoding="utf-8").splitlines():
            m = LINE_RE.match(line) or LINE_NOGEO_RE.match(line)
            if not m:
                out_lines.append(line)
                continue
            new_line = m.group(1) + m.group(2) + annotate(m.group(2), *qth)
            if new_line != line:
                changed += 1
            out_lines.append(new_line)
        total_lines += len(out_lines)
        total_changed += changed
        if changed and not dry:
            path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        print(f"{path.name}: {changed}/{len(out_lines)} zeilen neu annotiert")

    print(f"{'(dry) ' if dry else ''}gesamt: {total_changed}/{total_lines} zeilen geaendert")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
