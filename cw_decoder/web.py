"""Lokale Web-Ansicht der Empfangsdaten (FT8-Telegramme + Empfangskarte).

Nur localhost, nur Python-stdlib fuer den Server; die Karte wird im Browser
als interaktives Canvas gerendert (Pan/Zoom, Tag/Nacht-Grayline, klickbare
Stationspunkte). Weltgeometrie: vendor/cty/world.json (NaturalEarth, public
domain, per scripts/build_world_json.py erzeugt). Ein statisches PNG ist
weiterhin ueber /api/map.png abrufbar (matplotlib/cartopy).
Der eigene Standort kommt als Parameter (--qth-lat/--qth-lon bzw. .env) —
niemals aus Repo-Dateien.

Start: ./cw-web  (oder python3 -m cw_decoder.web --port 8730)
"""

import argparse
import io
import json
import math
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
DECODED_DIR = ROOT / "decoded"
LOG_DIR = ROOT / "logs"
WORLD_FILE = ROOT / "vendor" / "cty" / "world.json"

PAGE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Empfangsübersicht — lokal</title>
<style>
  :root { color-scheme: dark; }
  body { background: #101317; color: #eee; font-family: system-ui, sans-serif; margin: 0; padding: 12px; }
  h1 { font-size: 1.2em; margin: 0 0 8px; }
  .controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 10px; font-size: 0.9em; }
  input[type="datetime-local"] { background: #20262e; color: #eee; border: 1px solid #38414c; padding: 3px 6px; border-radius: 4px; }
  button { background: #20262e; color: #eee; border: 1px solid #38414c; padding: 4px 10px; border-radius: 4px; cursor: pointer; }
  button:hover { background: #2b333d; }
  table { border-collapse: collapse; width: 100%; font-family: "DejaVu Sans Mono", monospace; font-size: 0.85em; margin-top: 10px; }
  th { text-align: left; color: #b5bcc5; border-bottom: 1px solid #38414c; padding: 3px 8px; position: sticky; top: 0; background: #101317; }
  td { padding: 2px 8px; border-bottom: 1px solid #1c222b; white-space: nowrap; }
  .strong { color: #7cfc98; } .mid { color: #ffd166; } .weak { color: #ff9f5a; }
  .geo { color: #57d0e0; }
  #listwrap { max-height: 55vh; overflow-y: auto; }
  #status { color: #b5bcc5; font-size: 0.85em; margin-top: 6px; }
  #mapwrap { position: relative; }
  #mapcv { width: 100%; height: 56vh; display: block; border: 1px solid #38414c; border-radius: 6px; cursor: grab; }
  .panel { position: absolute; background: rgba(28,34,43,0.95); border: 1px solid #38414c;
           border-radius: 6px; padding: 8px 10px; font-size: 0.8em; line-height: 1.5; z-index: 5; }
  #legend { top: 8px; right: 8px; display: none; min-width: 170px; }
  #legendbtn { position: absolute; top: 8px; right: 8px; z-index: 4; }
  #popup { display: none; max-width: 260px; z-index: 6; }
  .popx { position: absolute; top: 2px; right: 6px; cursor: pointer; color: #9aa7b8; }
  .sw { display: inline-block; width: 14px; height: 3px; vertical-align: middle; margin-right: 6px; }
  .swd { display: inline-block; width: 10px; height: 10px; border-radius: 5px; vertical-align: middle; margin-right: 6px; }
</style>
</head>
<body>
<h1>Empfangsübersicht (lokal, offline)</h1>
<div class="controls">
  von <input type="datetime-local" id="from"> bis <input type="datetime-local" id="to">
  <button data-min="30">letzte 30 min</button>
  <button data-min="180">letzte 3 h</button>
  <button data-min="720">letzte 12 h</button>
  <button id="all">alles</button>
  <button id="center" title="Karte auf eigenen Standort zentrieren">⊙ Standort</button>
  <label><input type="checkbox" id="grayline" checked> Tag/Nacht</label>
  <label><input type="checkbox" id="auto"> alle 15 s aktualisieren</label>
</div>
<div id="mapwrap">
  <canvas id="mapcv"></canvas>
  <button id="legendbtn">ℹ Legende</button>
  <div id="legend" class="panel">
    <span class="sw" style="background:#c792ea;height:2px"></span>QSO-Pfad Station↔Station<br>
    <span class="sw" style="background:#7cfc98"></span>Empfang bei uns ≥ 0 dB<br>
    <span class="sw" style="background:#ffd166"></span>Empfang −12 bis 0 dB<br>
    <span class="sw" style="background:#ff9f5a"></span>Empfang &lt; −12 dB<br>
    <span class="swd" style="background:#ff4d6d"></span>unser Standort<br>
    <span class="swd" style="background:#ffd166"></span>Stand der Sonne<br>
    <span class="swd" style="background:#1a2a4a;border:1px solid #4a5a7a"></span>Nacht / Dämmerung (Grayline)<br>
    <div class="popx" id="legendx">×</div>
  </div>
  <div id="popup" class="panel"></div>
</div>
<div id="listwrap">
<table>
  <thead><tr><th>Zeit</th><th>SNR</th><th>dt</th><th>Hz</th><th>Telegramm</th><th>QSO-km</th><th>Stationen</th></tr></thead>
  <tbody id="rows"></tbody>
</table>
</div>
<div id="status">lädt …</div>
<script>
const rows = document.getElementById('rows');
const statusEl = document.getElementById('status');
const fromEl = document.getElementById('from');
const toEl = document.getElementById('to');
const cv = document.getElementById('mapcv');
const ctx = cv.getContext('2d');
const popup = document.getElementById('popup');
const D2R = Math.PI / 180, R2D = 180 / Math.PI;
let world = null, mapdata = null, markers = [];
let view = {clon: 174, clat: -30, zoom: 1};
let centered = false;

function isoLocal(d) {
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`;
}
function setRange(minutes) {
  const to = new Date(), from = new Date(to.getTime() - minutes*60000);
  fromEl.value = isoLocal(from); toEl.value = isoLocal(to);
}
document.querySelectorAll('button[data-min]').forEach(b =>
  b.onclick = () => { setRange(+b.dataset.min); refresh(); });
document.getElementById('all').onclick = () => { fromEl.value = ''; toEl.value = ''; refresh(); };
fromEl.onchange = toEl.onchange = refresh;
document.getElementById('center').onclick = () => {
  if (mapdata && mapdata.qth) { view.clon = mapdata.qth.lon; view.clat = mapdata.qth.lat; }
  view.zoom = 1; drawMap();
};
document.getElementById('grayline').onchange = drawMap;
document.getElementById('legendbtn').onclick = () => {
  const l = document.getElementById('legend');
  l.style.display = l.style.display === 'block' ? 'none' : 'block';
};
document.getElementById('legendx').onclick = () => document.getElementById('legend').style.display = 'none';

// ---------- projektion ----------
function ppd() { return cv.clientWidth / 360 * view.zoom; }
function wrapLon(l) { return ((l + 540) % 360) - 180; }
function proj(lon, lat) {
  const p = ppd(), w = cv.clientWidth, h = cv.clientHeight;
  const dx = wrapLon(lon - view.clon);
  return [w/2 + dx*p, h/2 - (lat - view.clat)*p];
}
function unproj(x, y) {
  const p = ppd(), w = cv.clientWidth, h = cv.clientHeight;
  return [wrapLon(view.clon + (x - w/2)/p), view.clat - (y - h/2)/p];
}

// ---------- sonne / grayline ----------
function sunPos(date) {
  const start = Date.UTC(date.getUTCFullYear(), 0, 0);
  const d = (date.getTime() - start) / 864e5;
  const g = 2 * Math.PI * (d - 1) / 365.2422;
  const decl = 0.006918 - 0.399912*Math.cos(g) + 0.070257*Math.sin(g)
    - 0.006758*Math.cos(2*g) + 0.000907*Math.sin(2*g)
    - 0.002697*Math.cos(3*g) + 0.00148*Math.sin(3*g);
  const eqt = 229.18 * (0.000075 + 0.001868*Math.cos(g) - 0.032077*Math.sin(g)
    - 0.014615*Math.cos(2*g) - 0.040849*Math.sin(2*g));
  const uth = date.getUTCHours() + date.getUTCMinutes()/60 + date.getUTCSeconds()/3600;
  return {lat: decl * R2D, lon: wrapLon((12 - uth - eqt/60) * 15)};
}
function sunAlt(lat, lon, sun) {
  const H = (lon - sun.lon) * D2R;
  return R2D * Math.asin(Math.sin(lat*D2R)*Math.sin(sun.lat*D2R)
    + Math.cos(lat*D2R)*Math.cos(sun.lat*D2R)*Math.cos(H));
}
function drawNight() {
  if (!document.getElementById('grayline').checked) return;
  const sun = sunPos(new Date());
  const stepLon = Math.max(0.5, 1.2 / view.zoom);
  const latStep = Math.max(0.25, 0.6 / view.zoom);
  for (let lon = view.clon - 180; lon < view.clon + 180; lon += stepLon) {
    const mid = lon + stepLon/2;
    const x0 = proj(lon, 0)[0], x1 = proj(lon + stepLon, 0)[0];
    if (x0 > cv.clientWidth || x1 < 0) continue;
    let state = sunAlt(-90, mid, sun) < -6 ? 2 : sunAlt(-90, mid, sun) < 0 ? 1 : 0;
    let runStart = -90;
    for (let lat = -90 + latStep; lat <= 90; lat += latStep) {
      const a = sunAlt(Math.min(90, lat), mid, sun);
      const s = a < -6 ? 2 : a < 0 ? 1 : 0;
      if (s !== state || lat >= 90 - latStep/2) {
        const end = s === state ? 90 : lat;
        if (state > 0) {
          const yA = proj(lon, runStart)[1], yB = proj(lon, end)[1];
          ctx.fillStyle = state === 2 ? 'rgba(5,10,26,0.42)' : 'rgba(96,80,160,0.22)';
          ctx.fillRect(x0, Math.min(yA, yB), Math.abs(x1 - x0) + 0.7, Math.abs(yB - yA));
        }
        runStart = end; state = s;
      }
    }
  }
}

// ---------- geometrie ----------
function drawLines(lines, style, lw) {
  const w = cv.clientWidth;
  ctx.strokeStyle = style; ctx.lineWidth = lw;
  ctx.beginPath();
  for (const line of lines) {
    let prev = proj(line[0][0], line[0][1]);
    ctx.moveTo(prev[0], prev[1]);
    for (let i = 1; i < line.length; i++) {
      const cur = proj(line[i][0], line[i][1]);
      if (Math.abs(cur[0] - prev[0]) > w/2) ctx.moveTo(cur[0], cur[1]);
      else ctx.lineTo(cur[0], cur[1]);
      prev = cur;
    }
  }
  ctx.stroke();
}
function drawGraticule() {
  const w = cv.clientWidth, h = cv.clientHeight;
  ctx.strokeStyle = '#3d4754'; ctx.lineWidth = 0.4; ctx.setLineDash([3, 4]);
  ctx.fillStyle = '#7a8a9c'; ctx.font = '9px system-ui';
  const step = view.zoom < 2 ? 30 : view.zoom < 6 ? 10 : 5;
  for (let lon = -180; lon <= 180; lon += step) {
    const x = proj(lon, 0)[0];
    if (x < -2 || x > w + 2) continue;
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
    if (x > 4 && x < w - 24) ctx.fillText(wrapLon(lon) + '°', x + 2, h - 4);
  }
  for (let lat = -75; lat <= 75; lat += step) {
    const y = proj(0, lat)[1];
    if (y < 10 || y > h) continue;
    ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke();
    ctx.fillText(lat + '°', 4, y - 3);
  }
  ctx.setLineDash([]);
}
function gcPoints(la, oa, lb, ob, n) {
  const f1 = la*D2R, l1 = oa*D2R, f2 = lb*D2R, l2 = ob*D2R;
  const sa1 = Math.sin(f1), ca1 = Math.cos(f1), sa2 = Math.sin(f2), ca2 = Math.cos(f2);
  const d = Math.acos(Math.min(1, Math.max(-1, sa1*sa2 + ca1*ca2*Math.cos(l2-l1))));
  if (d < 1e-6) return [[la, oa]];
  const sd = Math.sin(d), pts = [];
  for (let i = 0; i <= n; i++) {
    const t = i/n, A = Math.sin((1-t)*d)/sd, B = Math.sin(t*d)/sd;
    const x = A*ca1*Math.cos(l1) + B*ca2*Math.cos(l2);
    const y = A*ca1*Math.sin(l1) + B*ca2*Math.sin(l2);
    const z = A*sa1 + B*sa2;
    pts.push([R2D*Math.atan2(z, Math.hypot(x, y)), R2D*Math.atan2(y, x)]);
  }
  return pts;
}
function drawArc(la, oa, lb, ob, style, lw, alpha, dash) {
  const pts = gcPoints(Math.max(-85, Math.min(85, la)), oa, Math.max(-85, Math.min(85, lb)), ob, 64);
  const w = cv.clientWidth;
  ctx.strokeStyle = style; ctx.lineWidth = lw; ctx.globalAlpha = alpha;
  ctx.setLineDash(dash || []);
  ctx.beginPath();
  let prev = proj(pts[0][1], pts[0][0]);
  ctx.moveTo(prev[0], prev[1]);
  for (let i = 1; i < pts.length; i++) {
    const cur = proj(pts[i][1], pts[i][0]);
    if (Math.abs(cur[0] - prev[0]) > w/2) ctx.moveTo(cur[0], cur[1]);
    else ctx.lineTo(cur[0], cur[1]);
    prev = cur;
  }
  ctx.stroke();
  ctx.setLineDash([]); ctx.globalAlpha = 1;
}
function snrCol(b) { return b >= 0 ? '#7cfc98' : b >= -12 ? '#ffd166' : '#ff9f5a'; }
function drawStar(x, y, r) {
  ctx.beginPath();
  for (let i = 0; i < 10; i++) {
    const rr = i % 2 ? r*0.45 : r, a = i*Math.PI/5 - Math.PI/2;
    i ? ctx.lineTo(x + rr*Math.cos(a), y + rr*Math.sin(a)) : ctx.moveTo(x + rr*Math.cos(a), y + rr*Math.sin(a));
  }
  ctx.closePath(); ctx.fill();
}
function drawMarkers() {
  markers = [];
  const w = cv.clientWidth, h = cv.clientHeight;
  const showLabels = view.zoom >= 1 && mapdata.entities.length <= 120;
  for (const e of mapdata.entities) {
    const [x, y] = proj(e.lon, Math.max(-85, Math.min(85, e.lat)));
    if (x < -30 || x > w + 30 || y < -30 || y > h + 30) continue;
    const col = snrCol(e.best);
    ctx.fillStyle = col;
    ctx.beginPath(); ctx.arc(x, y, 4.5, 0, 7); ctx.fill();
    ctx.strokeStyle = 'rgba(0,0,0,0.65)'; ctx.lineWidth = 1; ctx.stroke();
    if (showLabels) {
      ctx.fillStyle = col; ctx.font = '9px system-ui';
      ctx.fillText(`${e.iso2} ${e.count}× max ${e.best >= 0 ? '+' : ''}${Math.round(e.best)}`, x + 7, y - 5);
    }
    markers.push({x, y, e});
  }
  if (mapdata.qth) {
    const [x, y] = proj(mapdata.qth.lon, mapdata.qth.lat);
    ctx.fillStyle = '#ff4d6d'; drawStar(x, y, 8);
  }
}
function drawMap() {
  ctx.fillStyle = '#101317';
  ctx.fillRect(0, 0, cv.clientWidth, cv.clientHeight);
  if (world) { drawLines(world.coast, '#6a7686', 0.6); drawLines(world.borders, '#3a4350', 0.4); }
  drawGraticule();
  drawNight();
  if (mapdata) {
    for (const pr of mapdata.pairs) {
      if (!pr.a || !pr.b) continue;
      drawArc(pr.a[0], pr.a[1], pr.b[0], pr.b[1], '#c792ea',
        0.7 + Math.min(1.6, pr.count * 0.25), Math.min(0.85, 0.35 + (pr.best + 20) * 0.02), null);
    }
    if (mapdata.qth) for (const e of mapdata.entities)
      drawArc(mapdata.qth.lat, mapdata.qth.lon, e.lat, e.lon, snrCol(e.best), 0.7, 0.4, [2, 4]);
    drawMarkers();
    if (document.getElementById('grayline').checked) {
      const sun = sunPos(new Date());
      const [sx, sy] = proj(sun.lon, Math.max(-85, Math.min(85, sun.lat)));
      ctx.fillStyle = '#ffe066'; ctx.beginPath(); ctx.arc(sx, sy, 5, 0, 7); ctx.fill();
      ctx.strokeStyle = 'rgba(255,224,102,0.5)'; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(sx, sy, 9, 0, 7); ctx.stroke();
    }
  }
}

// ---------- interaktion ----------
function fitCanvas() {
  const dpr = window.devicePixelRatio || 1;
  cv.width = Math.round(cv.clientWidth * dpr);
  cv.height = Math.round(cv.clientHeight * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  drawMap();
}
window.addEventListener('resize', fitCanvas);
let drag = null, dragged = false;
cv.addEventListener('mousedown', e => {
  drag = {x: e.clientX, y: e.clientY, clon: view.clon, clat: view.clat, moved: false};
  cv.style.cursor = 'grabbing';
});
window.addEventListener('mousemove', e => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (Math.abs(dx) + Math.abs(dy) > 3) { drag.moved = true; dragged = true; }
  const p = ppd();
  view.clon = wrapLon(drag.clon - dx / p);
  view.clat = Math.max(-75, Math.min(75, drag.clat + dy / p));
  drawMap();
});
window.addEventListener('mouseup', () => { drag = null; cv.style.cursor = 'grab'; });
cv.addEventListener('wheel', e => {
  e.preventDefault();
  const r = cv.getBoundingClientRect();
  const mx = e.clientX - r.left, my = e.clientY - r.top;
  const [lonAt, latAt] = unproj(mx, my);
  view.zoom = Math.max(0.8, Math.min(16, view.zoom * (e.deltaY < 0 ? 1.25 : 0.8)));
  const p = ppd();
  view.clon = wrapLon(lonAt - (mx - cv.clientWidth/2) / p);
  view.clat = Math.max(-75, Math.min(75, latAt + (my - cv.clientHeight/2) / p));
  drawMap();
}, {passive: false});
cv.addEventListener('click', e => {
  if (dragged) { dragged = false; return; }
  const r = cv.getBoundingClientRect();
  const mx = e.clientX - r.left, my = e.clientY - r.top;
  let best = null, bd = 15;
  for (const m of markers) {
    const d = Math.hypot(m.x - mx, m.y - my);
    if (d < bd) { bd = d; best = m; }
  }
  if (!best) { popup.style.display = 'none'; return; }
  const st = best.e;
  let html = `<b>${st.flag || ''} ${st.entity}</b> (${st.iso2})<br>` +
    `${st.count} Telegramme · best ${st.best >= 0 ? '+' : ''}${st.best.toFixed(0)} dB`;
  if (st.dist_km != null) html += `<br>${st.dist_km} km von hier`;
  if (st.calls && st.calls.length) {
    html += '<hr style="border-color:#38414c">' +
      st.calls.map(c => `<b>${c.call}</b> — ${c.count}× · ${c.best >= 0 ? '+' : ''}${c.best.toFixed(0)} dB`).join('<br>');
  }
  popup.innerHTML = html + '<div class="popx" id="popx">×</div>';
  popup.style.left = Math.min(mx + 12, cv.clientWidth - 250) + 'px';
  popup.style.top = Math.min(my + 12, cv.clientHeight - 140) + 'px';
  popup.style.display = 'block';
  document.getElementById('popx').onclick = () => popup.style.display = 'none';
});

// ---------- daten ----------
async function refresh() {
  const params = new URLSearchParams();
  if (fromEl.value) params.set('from', fromEl.value);
  if (toEl.value) params.set('to', toEl.value);
  const [mapRes, res] = await Promise.all([
    fetch('/api/map.json?' + params), fetch('/api/ft8?' + params)]);
  mapdata = await mapRes.json();
  if (mapdata.qth && !centered) { view.clon = mapdata.qth.lon; view.clat = mapdata.qth.lat; centered = true; }
  drawMap();
  const data = await res.json();
  rows.innerHTML = '';
  for (const m of data.messages.slice().reverse()) {
    const cls = m.snr_db >= 0 ? 'strong' : m.snr_db >= -12 ? 'mid' : 'weak';
    const geo = m.stations.map(s =>
      `<span class="geo">${s.flag} ${s.entity}${s.dist_km !== null ? ' ' + s.dist_km + ' km' : ''}</span>`
    ).join(' · ');
    const tr = document.createElement('tr');
    tr.innerHTML = `<td>${m.time}</td><td class="${cls}">${m.snr_db.toFixed(1)}</td>` +
      `<td>${m.dt_s.toFixed(2)}</td><td>${m.freq_hz}</td><td>${m.text}</td>` +
      `<td>${m.qso_km !== null ? m.qso_km + ' km' : ''}</td><td>${geo}</td>`;
    rows.appendChild(tr);
  }
  statusEl.textContent = `${data.messages.length} Telegramme im Zeitraum · Stand ${new Date().toLocaleTimeString('de-DE')}` +
    (data.qth_set ? '' : ' · KEIN Standort konfiguriert (Entfernungen/Karte deaktiviert)');
}
fetch('/api/world.json').then(r => r.json()).then(w => { world = w; drawMap(); });
fitCanvas();  // backing-store-groesse an css anpassen — sonst default 300x150
window.addEventListener('load', fitCanvas);
setRange(180);
refresh();
setInterval(() => { if (document.getElementById('auto').checked) refresh(); }, 15000);
setInterval(drawMap, 60000);  // termininator wandert
</script>
</body>
</html>
"""


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo is None:
            dt = dt.astimezone()
        return dt
    except ValueError:
        return None


def load_ft8_messages(t_from: datetime | None, t_to: datetime | None,
                      qth_lat: float | None = None, qth_lon: float | None = None) -> list[dict]:
    """Alle ft8-Telegramme aus den JSONL-Ereignisprotokollen, zeitgefiltert.

    Stationen werden beim Lesen aus dem Telegrammtext NEU aufgeloest
    (nicht die eingebetteten events): so profitieren historische
    protokolle von verbesserungen der ortungs-datenbanken nachtraeglich.
    """
    from .geo import describe_stations
    out = []
    for path in sorted(DECODED_DIR.glob("cw-events-*.jsonl")):
        try:
            for line in path.read_text(encoding="utf-8").splitlines():
                if '"kind":"ft8"' not in line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    continue
                slot = parse_time(event.get("slot_start"))
                if slot is None:
                    continue
                if t_from is not None and slot < t_from:
                    continue
                if t_to is not None and slot > t_to:
                    continue
                for msg in event.get("messages", []):
                    text = str(msg.get("text", ""))
                    sts = describe_stations(text, qth_lat, qth_lon)
                    out.append({
                        "time": slot.strftime("%d.%m. %H:%M:%S"),
                        "snr_db": float(msg.get("snr_db", 0.0)),
                        "dt_s": float(msg.get("dt_s", 0.0)),
                        "freq_hz": int(msg.get("freq_hz", 0)),
                        "text": text,
                        "stations": sts,
                        "qso_km": _qso_km(sts),
                        "slot_dt": slot,
                    })
        except OSError:
            continue
    out.sort(key=lambda m: m["slot_dt"])
    return out


_ENTDB: dict | None = None

def _entdb() -> dict:
    global _ENTDB
    if _ENTDB is None:
        from .geo import _load
        _ENTDB = {e["name"]: e for e in _load()["entities"]}
    return _ENTDB


def _st_ref(st: dict) -> tuple[float, float] | None:
    """Positionsreferenz einer station: eigene koordinate (feinortung)
    bevorzugt, sonst entity-referenzpunkt."""
    if "lat" in st and "lon" in st:
        return st["lat"], st["lon"]
    ent = _entdb().get(st.get("entity"))
    if ent:
        return ent["lat"], ent["lon"]
    return None


def _qso_km(stations: list[dict]) -> int | None:
    """Grosskreis-Distanz zwischen den zwei ersten Entities des Telegramms."""
    if len(stations) < 2 or stations[0].get("entity") == stations[1].get("entity"):
        return None
    from .geo import haversine_km
    a, b = _st_ref(stations[0]), _st_ref(stations[1])
    if a is None or b is None:
        return None
    return round(haversine_km(a[0], a[1], b[0], b[1]))


def aggregate_map(messages: list[dict],
                  qth_lat: float | None, qth_lon: float | None) -> dict:
    """Aggregat fuer /api/map.json: entities (feinortungs-koordinaten,
    anzahl, bester snr, top-callsigns) + qso-paare."""
    from .geo import haversine_km
    agg: dict[str, dict] = {}
    pairs: dict[tuple, dict] = {}
    for msg in messages:
        sts = msg["stations"]
        for st in sts:
            ent = agg.setdefault(st["entity"], {
                "entity": st["entity"], "iso2": st.get("iso2", ""),
                "flag": st.get("flag", ""), "lat": None, "lon": None,
                "best": -99.0, "count": 0, "calls": {},
            })
            ent["count"] += 1
            call = st.get("call")
            if call:
                c = ent["calls"].get(call)
                if c is None:
                    ent["calls"][call] = {"call": call, "count": 1, "best": msg["snr_db"]}
                else:
                    c["count"] += 1
                    c["best"] = max(c["best"], msg["snr_db"])
            if msg["snr_db"] >= ent["best"]:
                ent["best"] = msg["snr_db"]
                ref = _st_ref(st)
                if ref:
                    ent["lat"], ent["lon"] = ref
        if len(sts) >= 2 and sts[0]["entity"] != sts[1]["entity"]:
            key = tuple(sorted((sts[0]["entity"], sts[1]["entity"])))
            p = pairs.setdefault(key, {"count": 0, "best": -99.0, "a": None, "b": None})
            p["count"] += 1
            if msg["snr_db"] >= p["best"]:
                p["best"] = msg["snr_db"]
                p["a"], p["b"] = _st_ref(sts[0]), _st_ref(sts[1])

    entdb = _entdb()
    ents = []
    for name, ent in agg.items():
        if ent["lat"] is None:
            ref = entdb.get(name)
            if ref is None:
                continue
            ent["lat"], ent["lon"] = ref["lat"], ref["lon"]
        if qth_lat is not None and qth_lon is not None:
            ent["dist_km"] = round(haversine_km(qth_lat, qth_lon, ent["lat"], ent["lon"]))
        else:
            ent["dist_km"] = None
        ent["calls"] = sorted(ent["calls"].values(), key=lambda c: (-c["best"], -c["count"]))[:6]
        ents.append(ent)
    ents.sort(key=lambda e: -e["count"])
    return {
        "qth": {"lat": qth_lat, "lon": qth_lon} if qth_lat is not None else None,
        "entities": ents,
        "pairs": [p for p in pairs.values() if p["a"] and p["b"]],
    }


_WORLD_CACHE: bytes | None = None

def _world_json() -> bytes:
    global _WORLD_CACHE
    if _WORLD_CACHE is None:
        try:
            _WORLD_CACHE = WORLD_FILE.read_bytes()
        except OSError:
            _WORLD_CACHE = b'{"coast":[],"borders":[]}'
    return _WORLD_CACHE


class MapRenderer:
    """Statische PNG-Empfangskarte (/api/map.png) — azimutal-fallback bleibt
    fuer export erhalten; die hauptansicht ist das interaktive canvas."""

    def __init__(self, qth_lat: float | None, qth_lon: float | None):
        self.qth_lat = qth_lat
        self.qth_lon = qth_lon
        self.lock = threading.Lock()

    def render(self, messages: list[dict]) -> bytes | None:
        if self.qth_lat is None or self.qth_lon is None:
            return None
        with self.lock:  # matplotlib ist nicht thread-sicher
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt

            try:
                import cartopy.crs as ccrs
                import cartopy.feature as cfeature
            except ImportError:
                ccrs = None

            data = aggregate_map(messages, self.qth_lat, self.qth_lon)
            agg = {e["entity"]: e for e in data["entities"]}
            pairs = data["pairs"]

            fig = plt.figure(figsize=(13, 7), dpi=100)
            if ccrs is not None:
                # pazifik-zentrierte standard-weltansicht: der eigene standort
                # liegt mittig statt am kartenrand
                proj = ccrs.PlateCarree(central_longitude=self.qth_lon)
                ax = fig.add_subplot(1, 1, 1, projection=proj)
                ax.set_facecolor("#16202b")
                ax.set_global()
                try:
                    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#2c3440", edgecolor="none", zorder=1)
                    ax.add_feature(cfeature.COASTLINE.with_scale("50m"), linewidth=0.4, edgecolor="#6a7686", zorder=2)
                    ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.25, edgecolor="#3d4754", zorder=2)
                except Exception:
                    pass  # naturalearth nicht greifbar -> karte ohne kuesten
                grid = ax.gridlines(draw_labels=True, linewidth=0.3, color="#3d4754", linestyle="--", zorder=3)
                grid.top_labels = False
                grid.right_labels = False
                for text in grid.bottom_label_artists + grid.left_label_artists:
                    text.set_color("#7a8a9c")
                    text.set_fontsize(7)
                geo = ccrs.Geodetic()
                pc = ccrs.PlateCarree()
            else:
                # fallback ohne cartopy: lon/lat einfach als x/y (equirektangulaer)
                ax = fig.add_subplot(1, 1, 1)
                ax.set_facecolor("#16202b")
                ax.set_xlim(-180, 180)
                ax.set_ylim(-90, 90)
                ax.set_xlabel("Lon", color="#7a8a9c")
                ax.set_ylabel("Lat", color="#7a8a9c")
                ax.grid(True, linewidth=0.3, color="#3d4754", linestyle="--")
                ax.tick_params(colors="#7a8a9c", labelsize=7)
                geo = pc = None

            # pol-clamp: entity-referenzpunkte wie antarktis (-90) erzeugen
            # degenerierte boegen auf PlateCarree -> bei +-85 deckeln
            clat = lambda lat: max(-85.0, min(85.0, lat))

            # qso-boegen: station <-> station (violett, nach snr-staerke)
            for p in pairs:
                (la, oa), (lb, ob) = p["a"], p["b"]
                lw = 0.7 + min(1.6, p["count"] * 0.25)
                alpha = min(0.85, 0.35 + (p["best"] + 20) * 0.02)
                if pc is not None:
                    ax.plot([oa, ob], [clat(la), clat(lb)],
                            color="#c792ea", lw=lw, alpha=alpha, zorder=4, transform=geo)
                else:
                    ax.plot([oa, ob], [clat(la), clat(lb)],
                            color="#c792ea", lw=lw, alpha=alpha, zorder=4)

            # empfangs-boegen: qth -> station (snr-farbcodiert, duenn/gestrichelt)
            for name, ent in agg.items():
                lat, lon = ent["lat"], ent["lon"]
                best = ent["best"]
                color = "#7cfc98" if best >= 0 else "#ffd166" if best >= -12 else "#ff9f5a"
                if pc is not None:
                    ax.plot([self.qth_lon, lon], [self.qth_lat, clat(lat)],
                            color=color, lw=0.7, alpha=0.45, linestyle=":", zorder=4, transform=geo)
                    ax.plot([lon], [clat(lat)], marker="o", color=color, markersize=6,
                            zorder=5, transform=pc)
                    ax.text(lon + 1.5, clat(lat) + 1.5,
                            f'{ent["iso2"]} {ent["count"]}× max {best:+.0f}',
                            color=color, fontsize=8, zorder=6, transform=pc)
                else:
                    ax.plot([self.qth_lon, lon], [self.qth_lat, clat(lat)],
                            color=color, lw=0.7, alpha=0.45, linestyle=":", zorder=4)
                    ax.plot([lon], [clat(lat)], marker="o", color=color, markersize=6, zorder=5)
                    ax.text(lon + 1.5, clat(lat) + 1.5,
                            f'{ent["iso2"]} {ent["count"]}× max {best:+.0f}', color=color, fontsize=8, zorder=6)

            ax.set_title("Empfangskarte — QSO-Pfade (violett) + Empfang (farbig, gepunktet)",
                         color="#dfe6ee", fontsize=11)
            from matplotlib.lines import Line2D
            ax.legend(handles=[
                Line2D([0], [0], color="#c792ea", lw=1.5, label="QSO-Pfad Station↔Station"),
                Line2D([0], [0], color="#7cfc98", lw=0.9, linestyle=":", label="Empfang bei uns ≥ 0 dB"),
                Line2D([0], [0], color="#ffd166", lw=0.9, linestyle=":", label="Empfang −12 bis 0 dB"),
                Line2D([0], [0], color="#ff9f5a", lw=0.9, linestyle=":", label="Empfang < −12 dB"),
                Line2D([0], [0], marker="*", color="w", markerfacecolor="#ff4d6d",
                       markersize=11, lw=0, label="unser Standort"),
            ], loc="lower left", fontsize=7, facecolor="#1c222b", edgecolor="#38414c",
               labelcolor="#dfe6ee", framealpha=0.9)
            if pc is not None:
                ax.plot([self.qth_lon], [self.qth_lat], marker="*", color="#ff4d6d", markersize=14,
                        zorder=7, transform=pc)
            else:
                ax.plot([self.qth_lon], [self.qth_lat], marker="*", color="#ff4d6d", markersize=14, zorder=7)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight", facecolor="#101317")
            plt.close(fig)
            return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    renderer: MapRenderer  # vom server gesetzt

    def log_message(self, fmt, *args):  # leise bleiben
        pass

    def _send(self, body: bytes, ctype: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        url = urlparse(self.path)
        query = parse_qs(url.query)
        t_from = parse_time((query.get("from") or [None])[0])
        t_to = parse_time((query.get("to") or [None])[0])
        if url.path == "/" or url.path == "/index.html":
            self._send(PAGE.encode("utf-8"), "text/html; charset=utf-8")
        elif url.path == "/api/ft8":
            messages = load_ft8_messages(t_from, t_to, self.renderer.qth_lat, self.renderer.qth_lon)
            for m in messages:
                del m["slot_dt"]
            body = json.dumps({
                "messages": messages,
                "qth_set": self.renderer.qth_lat is not None,
            }, ensure_ascii=False).encode("utf-8")
            self._send(body, "application/json; charset=utf-8")
        elif url.path == "/api/map.json":
            messages = load_ft8_messages(t_from, t_to, self.renderer.qth_lat, self.renderer.qth_lon)
            body = json.dumps(
                aggregate_map(messages, self.renderer.qth_lat, self.renderer.qth_lon),
                ensure_ascii=False).encode("utf-8")
            self._send(body, "application/json; charset=utf-8")
        elif url.path == "/api/world.json":
            self._send(_world_json(), "application/json; charset=utf-8")
        elif url.path == "/api/map.png":
            messages = load_ft8_messages(t_from, t_to, self.renderer.qth_lat, self.renderer.qth_lon)
            png = self.renderer.render(messages)
            if png is None:
                self.send_error(503, "Standort nicht konfiguriert (.env: CW_QTH_LAT/CW_QTH_LON)")
                return
            self._send(png, "image/png")
        else:
            self.send_error(404)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="cw-web", description="Lokale Web-Ansicht der Empfangsdaten (nur localhost)")
    parser.add_argument("--port", type=int, default=8730)
    parser.add_argument("--qth-lat", type=float)
    parser.add_argument("--qth-lon", type=float)
    args = parser.parse_args(argv)
    Handler.renderer = MapRenderer(args.qth_lat, args.qth_lon)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"läuft: http://127.0.0.1:{args.port}  (nur lokal, Strg+C beendet)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
