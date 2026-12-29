#!/usr/bin/env python3
"""Baut alle lokalen Feinortungs-Tabellen vendor/cty/*-qth.json neu.

Ablauf:
1. scripts/qth-sources.json lesen (manifest mit quellen je land;
   builder ohne manifest-eintrag gelten als eQSL-typ — der helper
   laedt die laenderliste selbst).
2. geonames-dumps aller benoetigten laender nach /tmp/geonames-*/
   laden (fehlende/fehlerhafte zips neu).
3. quellen beschaffen: download/unzip/pdftotext automatisch,
   'manual'-quellen mit url+hinweis auflisten.
4. alle build_*_qth.py / build_*_regions.py laufen lassen, deren
   eingaben vorhanden sind.

Aufruf: python3 scripts/rebuild_qth.py [--nur-geonames] [--nur-build] [land ...]
"""

import json
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
MANIFEST = json.loads((SCRIPTS / "qth-sources.json").read_text(encoding="utf-8"))
UA = {"User-Agent": "Mozilla/5.0 (cw-decoder qth-rebuild)"}


def fetch(url: str, dest: Path, curl_k: bool = False) -> bool:
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        req = urllib.request.Request(url, headers=UA)
        ctx = None
        if curl_k:
            import ssl
            ctx = ssl.create_default_context()
            ctx.check_hostname = False
            ctx.verify_mode = ssl.CERT_NONE
        dest.write_bytes(urllib.request.urlopen(req, timeout=180, context=ctx).read())
        return dest.stat().st_size > 500
    except Exception as e:  # noqa: BLE001
        print(f"    ! download fehlgeschlagen: {e}")
        return False


def geonames(isos: set[str]) -> None:
    tmp = Path("/tmp")
    for iso in sorted(isos):
        d = tmp / f"geonames-{iso}"
        if (d / f"{iso.upper()}.txt").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        # dir-name kann suffix tragen (pl-dump -> PL.zip)
        base = iso.split("-")[0].upper()
        z = tmp / f"{base}.zip"
        print(f"  geonames {iso} ...", end=" ", flush=True)
        if fetch(f"https://download.geonames.org/export/dump/{base}.zip", z):
            with zipfile.ZipFile(z) as zf:
                zf.extractall(d)
            print("ok")
        else:
            print("FEHLER")


def beschaffe(land: str, quelle: dict) -> str:
    """besorgt eine quelle; rueckgabe 'ok'|'manual'|'fehler'."""
    file = ROOT / quelle["file"]
    typ = quelle["typ"]
    # bei pdftotext zaehlt das konvertierte ziel, nicht das pdf
    pruefziel = ROOT / quelle["ziel"] if typ == "pdftotext" else file
    if pruefziel.exists():
        return "ok"
    if typ in ("manual", "eqsl", "none"):
        return typ
    url = quelle.get("url", "")
    if typ == "download":
        ok = fetch(url, file, quelle.get("curl_k", False))
    elif typ == "unzip_member":
        ok = fetch(url, file, quelle.get("curl_k", False))
        if ok:
            with zipfile.ZipFile(file) as zf:
                ziel = ROOT / quelle["ziel"]
                ziel.mkdir(parents=True, exist_ok=True)
                for m in quelle["member"]:
                    hits = [n for n in zf.namelist()
                            if Path(n).name == m or (m.startswith("*") is False and n == m)
                            or (m.endswith("*") and Path(n).name.startswith(m[:-1]))
                            or (m.startswith("*") and Path(n).name.endswith(m[1:]))]
                    for h in hits:
                        with zf.open(h) as src, open(ziel / Path(h).name, "wb") as dst:
                            dst.write(src.read())
    elif typ == "pdftotext":
        # url ist landing-hinweis; pdf muss schon da sein (manual-artig)
        if not file.exists():
            return "manual"
        ziel = ROOT / quelle["ziel"]
        ziel.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(["pdftotext", f"-{quelle['mode']}", str(file), str(ziel)])
        ok = r.returncode == 0 and ziel.exists()
    else:
        ok = False
    return "ok" if ok else "fehler"


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    only_geo = "--nur-geonames" in sys.argv
    only_build = "--nur-build" in sys.argv
    laender = MANIFEST["laender"]
    ziele = args or sorted(set(laender) | {
        p.stem.replace("build_", "").replace("_qth", "")
        for p in SCRIPTS.glob("build_*_qth.py")
    })

    # geonames-isos sammeln (manifest + docstring-scan der builder)
    isos = set()
    for land in ziele:
        for q in laender.get(land, {}).get("quellen", []):
            pass
        for iso in laender.get(land, {}).get("geonames", []):
            isos.add(iso)
    if not only_build:
        print("== geonames ==")
        geonames(isos)
        if only_geo:
            return 0
        print("== quellen ==")
    manual = []
    for land in ziele:
        ein = laender.get(land)
        if not ein:
            print(f"  {land}: eQSL (auto)")
            continue
        for q in ein.get("quellen", []):
            st = beschaffe(land, q)
            if st == "manual":
                manual.append((land, q["file"], q.get("url", ""), q.get("hinweis", "")))
            print(f"  {land}: {q['typ']} -> {st}")

    print("== builder ==")
    for land in ziele:
        ein = laender.get(land, {})
        name = ein.get("skript") or f"build_{land}_qth.py"
        skript = SCRIPTS / name
        if not skript.exists():
            continue
        fehlt = [q["file"] for q in ein.get("quellen", [])
                 if q["typ"] not in ("eqsl", "none", "manual")
                 and not (ROOT / q["file"]).exists()]
        fehlt += [q["file"] for q in ein.get("quellen", [])
                  if q["typ"] == "manual" and not (ROOT / q["file"]).exists()]
        if fehlt:
            print(f"  {land}: uebersprungen ({fehlt[0]} fehlt)")
            continue
        r = subprocess.run([sys.executable, str(skript)], capture_output=True, text=True)
        print(f"  {land}: {'ok' if r.returncode == 0 else 'FEHLER'} — {(r.stdout or '').strip().splitlines()[:1]}")

    if manual:
        print("\n== manuell zu besorgen ==")
        for land, f, url, hin in manual:
            print(f"  [{land}] {url}\n       -> {f}  ({hin})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
