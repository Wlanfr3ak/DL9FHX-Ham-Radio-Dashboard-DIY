#!/usr/bin/env python3
"""Konvertiert NaturalEarth-Shapefiles (lokaler cartopy-Cache) in ein kompaktes
JSON fuer die interaktive Webkarte. Quelle: NaturalEarth (public domain).

Liest ne_50m_coastline + ne_50m_admin_0_boundary_lines_land aus dem cartopy-
Download-Cache (~/.local/share/cartopy) und schreibt vendor/cty/world.json:
  {"coast": [[[lon,lat],...],...], "borders": [...]}

Koordinaten auf 2 Dezimalstellen gerundet (~1 km) — fuer die Uebersichtskarte
reichlich, haelt die Datei klein. Shapefile-Parsing rein per struct (stdlib).

Lauf: python3 scripts/build_world_json.py
"""

import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NE_DIR = Path.home() / ".local/share/cartopy/shapefiles/natural_earth"
OUT = ROOT / "vendor/cty/world.json"


def read_shp(path: Path) -> list[list[tuple[float, float]]]:
    """Alle PolyLines aus einem ESRI-Shapefile (nur Typ 3/5 benoetigt)."""
    data = path.read_bytes()
    lines: list[list[tuple[float, float]]] = []
    pos = 100  # Header ueberspringen
    while pos < len(data):
        _rec_no, rec_len = struct.unpack(">2i", data[pos:pos + 8])
        body = data[pos + 8: pos + 8 + rec_len * 2]
        pos += 8 + rec_len * 2
        if not body:
            break
        stype = struct.unpack("<i", body[:4])[0]
        if stype == 0:
            continue
        if stype not in (3, 5):  # PolyLine / Polygon
            continue
        _bbox = struct.unpack("<4d", body[4:36])
        nparts, npoints = struct.unpack("<2i", body[36:44])
        parts = struct.unpack(f"<{nparts}i", body[44:44 + 4 * nparts])
        poff = 44 + 4 * nparts
        pts = [struct.unpack("<2d", body[poff + 16 * i: poff + 16 * i + 16])
               for i in range(npoints)]
        for i, start in enumerate(parts):
            end = parts[i + 1] if i + 1 < nparts else npoints
            lines.append(pts[start:end])
    return lines


def simplify(line: list[tuple[float, float]], tol_deg: float = 0.05) -> list[list[float]]:
    """Douglas-Peucker-light: Punkte mit kleinem Abstand zum Vorgaenger droppen,
    dann runden."""
    out: list[list[float]] = []
    last = (1e9, 1e9)
    for x, y in line:
        if abs(x - last[0]) + abs(y - last[1]) >= tol_deg:
            last = (x, y)
            out.append([round(x, 2), round(y, 2)])
    if out and out[-1] != [round(line[-1][0], 2), round(line[-1][1], 2)]:
        out.append([round(line[-1][0], 2), round(line[-1][1], 2)])
    return out


def main() -> int:
    coast_shp = NE_DIR / "physical/ne_50m_coastline.shp"
    border_shp = NE_DIR / "cultural/ne_50m_admin_0_boundary_lines_land.shp"
    if not coast_shp.exists():
        print(f"fehlt: {coast_shp} — einmalig mit cartopy rendern, dann neu laufen", file=sys.stderr)
        return 1
    world = {
        "coast": [simplify(l) for l in read_shp(coast_shp)],
        "borders": [simplify(l) for l in read_shp(border_shp)] if border_shp.exists() else [],
    }
    world["coast"] = [l for l in world["coast"] if len(l) >= 2]
    world["borders"] = [l for l in world["borders"] if len(l) >= 2]
    OUT.write_text(json.dumps(world, separators=(",", ":")), encoding="utf-8")
    kb = OUT.stat().st_size // 1024
    print(f"{OUT}: {len(world['coast'])} kuestenlinien, {len(world['borders'])} grenzen, {kb} KiB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
