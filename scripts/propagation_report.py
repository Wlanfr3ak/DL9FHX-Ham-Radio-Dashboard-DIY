#!/usr/bin/env python3
"""propagation_report.py — one-page PDF summary of received propagation.

Reads decoded/cw-events-*.jsonl, aggregates FT8 entities per DXCC,
draws a Pacific-centered world map with great-circle arcs from the QTH
and renders a single-page PDF (English) to analysis/.

Usage:  python3 scripts/propagation_report.py [out.pdf]
"""
import glob
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from cw_decoder.geo import lookup_callsign, haversine_km  # noqa: E402

import os
QTH_LAT = float(os.environ.get("CW_QTH_LAT", "-39.93"))
QTH_LON = float(os.environ.get("CW_QTH_LON", "175.05"))


def collect() -> tuple[dict, dict]:
    """entity -> aggregate; returns (agg, meta)."""
    agg = {}
    meta = {"slots": 0, "msgs": 0, "first": None, "last": None}
    for f in sorted((ROOT / "decoded").glob("cw-events-*.jsonl")):
        for line in open(f, encoding="utf-8", errors="replace"):
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            wt = ev.get("wall_time")
            if wt:
                meta["first"] = wt if meta["first"] is None else min(meta["first"], wt)
                meta["last"] = wt if meta["last"] is None else max(meta["last"], wt)
            if ev.get("kind") != "ft8":
                continue
            meta["slots"] += 1
            for m in ev.get("messages", []):
                meta["msgs"] += 1
                for st in m.get("stations", []):
                    ent = st.get("entity")
                    if not ent:
                        continue
                    rec = lookup_callsign(st.get("call", "")) or {}
                    a = agg.setdefault(ent, {
                        "entity": ent, "iso2": st.get("iso2", "?"),
                        "best": -99.0, "count": 0, "call": "",
                        "lat": None, "lon": None, "dist": st.get("dist_km"),
                    })
                    a["count"] += 1
                    snr = m.get("snr_db", -99)
                    if snr > a["best"]:
                        a["best"] = snr
                        a["call"] = st.get("call", "")
                    if a["lat"] is None and rec.get("lat") is not None:
                        a["lat"], a["lon"] = rec["lat"], rec["lon"]
    return agg, meta


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else str(
        ROOT / "analysis" / "propagation-report.pdf")
    agg, meta = collect()
    ents = [a for a in agg.values() if a["lat"] is not None]
    if not ents:
        print("keine Entities mit Koordinaten gefunden"); return

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature

    proj = ccrs.PlateCarree(central_longitude=QTH_LON)
    fig = plt.figure(figsize=(16.5, 9.4), dpi=150)
    ax = fig.add_subplot(1, 1, 1, projection=proj)
    ax.set_facecolor("#0e1520")
    ax.set_global()
    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#232c3a",
                   edgecolor="none", zorder=1)
    ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.35,
                   edgecolor="#5a6a80", zorder=2)
    ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.2,
                   edgecolor="#39424f", zorder=2)
    gl = ax.gridlines(draw_labels=True, linewidth=0.25, color="#39424f",
                      linestyle="--", zorder=3)
    gl.top_labels = gl.right_labels = False
    for t in gl.bottom_label_artists + gl.left_label_artists:
        t.set_color("#7a8a9c"); t.set_fontsize(6)

    geo = ccrs.Geodetic()
    pc = ccrs.PlateCarree()
    clat = lambda lat: max(-85.0, min(85.0, lat))
    color = lambda s: "#7cfc98" if s >= 15 else "#ffd166" if s >= 10 else "#ff9f5a"

    # alle boegen + punkte
    for a in sorted(ents, key=lambda e: e["best"]):
        c = color(a["best"])
        ax.plot([QTH_LON, a["lon"]], [QTH_LAT, clat(a["lat"])],
                color=c, lw=0.55, alpha=0.38, linestyle=":", zorder=4,
                transform=geo)
        ax.plot([a["lon"]], [clat(a["lat"])], marker="o", color=c,
                markersize=4, zorder=5, transform=pc)

    # labels nur fuer die top-entities (nach dist/snr), damit lesbar
    top = sorted(ents, key=lambda e: (e["dist"] or 0), reverse=True)[:38]
    for a in top:
        ax.text(a["lon"] + 1.2, clat(a["lat"]) + 1.2,
                f'{a["iso2"]} {a["best"]:+.0f}', color=color(a["best"]),
                fontsize=5.6, zorder=6, transform=pc,
                bbox=dict(boxstyle="round,pad=0.12", fc="#10161f88",
                          ec="none", alpha=0.7))

    ax.plot([QTH_LON], [QTH_LAT], marker="*", color="#ff4d6d",
            markersize=16, zorder=7, transform=pc)

    n = len(ents)
    best = max(ents, key=lambda e: e["best"])
    far = max(ents, key=lambda e: e["dist"] or 0)
    first = (meta["first"] or "")[:10]
    last = (meta["last"] or "")[:10]
    ax.set_title(
        f"DL9FHX/ZL — Received Propagation Summary  ({first} … {last} UTC)",
        color="#dfe6ee", fontsize=15, pad=12)

    stats = (f"{n} DXCC entities heard  ·  {meta['msgs']} FT8 messages in "
             f"{meta['slots']} slots\n"
             f"Strongest: {best['entity']} ({best['call']}) {best['best']:+.0f} dB\n"
             f"Farthest: {far['entity']} ~{far['dist']} km\n"
             f"Station: EFHW 21 m @ 2 m, FT-897 + Digirig — RX only")
    ax.text(0.012, 0.015, stats, transform=ax.transAxes, fontsize=8.5,
            color="#dfe6ee", va="bottom", ha="left",
            bbox=dict(boxstyle="round,pad=0.5", fc="#141c27dd",
                      ec="#38414c"))

    from matplotlib.lines import Line2D
    ax.legend(handles=[
        Line2D([0], [0], color="#7cfc98", lw=1.2, linestyle=":",
               label="best SNR ≥ +15 dB"),
        Line2D([0], [0], color="#ffd166", lw=1.2, linestyle=":",
               label="+10 … +15 dB"),
        Line2D([0], [0], color="#ff9f5a", lw=1.2, linestyle=":",
               label="< +10 dB"),
        Line2D([0], [0], marker="*", color="w", markerfacecolor="#ff4d6d",
               markersize=11, lw=0, label="QTH Whanganui, ZL"),
    ], loc="lower right", fontsize=8, facecolor="#141c27dd",
       edgecolor="#38414c", labelcolor="#dfe6ee")

    fig.savefig(out, format="pdf", bbox_inches="tight", facecolor="#0b0f16")
    plt.close(fig)
    print(f"{out}  ({n} entities, {meta['msgs']} msgs)")


if __name__ == "__main__":
    main()
