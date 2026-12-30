# AGENTS.md — CW-Decoder

## Regeln für Änderungen (verbindlich)

1. **Versionsnummer hochzählen:** Bei JEDER Änderung am Code oder an den
   Konfigurationsvorlagen erhöhen (Semantic Versioning: MAJOR.MINOR.PATCH).
   Die Version steht in `cw_decoder/__init__.py` als `__version__`.
2. **Changelog pflegen:** Bei JEDER Änderung einen ausführlichen Eintrag im
   Changelog unten ergänzen – was, warum, betroffene Dateien.
3. **Keine externen Abhängigkeiten** ohne ausdrückliche Freigabe des Users –
   das Projekt soll ohne externe Abhängigkeiten und offline lauffähig bleiben.
   Ausnahmen müssen abgesprochen und in requirements und README deutlich sein.
   (Bestehende, vom User akzeptierte Ausnahmen: morse-rs als vendored Binary in `vendor/`,
   ft8_lib als vendored Quelltext in `vendor/ft8_lib/` seit 0.2.0 — MIT, lokal per gcc gebaut.)
4. **Geheimnisse niemals in committete Dateien** schreiben. Passwörter
   ausschließlich über `.env` / `env:VARIABLE`-Referenzen.
5. **Kommentare und Nutzertexte auf Deutsch** (persönliches Projekt des Users).
6. **README.md pflegen** – bei allen Schritten immer die README.md mitpflegen.
7. **Release erstellen:** Zu jeder neuen `__version__` gehört ein Git-Tag
   `vX.Y.Z` plus GitHub-Release. Release-Text: `## Aenderungen gegenueber <vorherige>`,
   ASCII ohne Umlaute, Verweis auf den AGENTS.md-Changelog; der Tag zeigt auf den Versions-Commit.
8. **GitHub-Kompatibilität:** Sensible Inhalte kommen nie ins Repo; alles
   Sensible gehört in `.gitignore`.
9. **Datenschutz/Datensparsamkeit:** Keine personenbezogenen Inhalte, Orte,
   Verlinkungen oder Erwähnungen in committeten Dateien. Auf mögliche
   Informationen dieser Art ist immer hinzuweisen.
10. **Feinortungs-Tabelle pflegen:** Die Abdeckungstabelle
    „Feinortungs-Abdeckung" (weiter unten) listet ALLE relevanten
    Entities/Länder mit Quelle, Skript, Trefferzahl, Genauigkeit und Status.
    Bei jeder neuen Ländertabelle, Quellenänderung oder Recherche dort
    aktualisieren — ein Mensch soll auf einen Blick den Stand sehen.

11. **AI-Markierung:** Das Projekt wird mit AI-Unterstuetzung (Devin,
    Cognition) entwickelt und gepflegt. Der „AI-assisted project"-Hinweis
    im Kopf der README bleibt erhalten; Commits, Pull Requests und Releases
    kennzeichnen den AI-Ursprung („Generated with Devin" /
    Co-Authored-By-Trailer). Der Operator (DL9FHX) fuehrt Aufsicht,
    verifiziert am Funkgeraet und entscheidet.

### Projekt­spezifisch sensibel (NICHT committen!):
- `recordings/`, `recordings-cleaned*/` — Audiomitschnitte (können personenbezogene Inhalte enthalten)
- `analysis/empfangskarte*.png`, `analysis/callsign-hits.json` — enthalten den genauen Empfangsstandort
- `decoded/`, `logs/` — Ereignisprotokolle/Sitzungsmetadaten mit dist_km-Werten und lokalen Pfaden (Standort ableitbar)
- `vendor/cty/*-qth.json`, `vendor/cty/qrz-cache.json` — aus Halterregistern abgeleitete Call→Ort-Tabellen (personenbezogene Herkunft)
- Jegliche Standortangaben des Operators gehören nicht ins Repo; im Code nur generisch als konfigurierbarer Parameter.

---

## Changelog

### 0.9.8 — 2026-12-30
- `scripts/propagation_report.py` neu: Einseiten-Report aller
  FT8-Empfaenge — pazifik-zentrierte Weltkarte mit Grosskreis-Boegen zu
  allen Entities (SNR-farbcodiert), Top-Labels, Statistik-Box;
  rendert PDF (analysis/, gitignoriert) bzw. PNG.
- `docs/propagation-map.png`: aktuelle Empfangskarte (22.–29.12.,
  113 Entities) als Repo-Bild; in README eingebettet als visueller
  Nachweis der Stationsreichweite.
- Betroffen: scripts/propagation_report.py (neu),
  docs/propagation-map.png (neu), README.md.

### 0.9.7 — 2026-12-29
- `docs/cw-tx-ausbau.md` neu: zwei dokumentierte Wege vom PC zum
  CW-Senden — Weg 1 Audio-CW ueber selbstgebautes Digirig-Datenkabel
  (DATA-Port-Pinbelegung, getasteter Sinuston = echtes CW, PTT via
  `bin/digirig-ptt`/GPIO3) und Weg 2 klassisches RTS→KEY-Keying mit
  NPN-Transistor/Optokoppler an der 3,5-mm-KEY-Buchse (cwdaemon/FLdigi).
- `docs/einkaufsliste.md`: Teilelisten fuer beide Wege ergaenzt
  (Mini-DIN-6, USB-Seriell-Adapter, Transistor/Optokoppler, Klinke,
  CAT-Kabel).
- `bin/digirig-ptt` neu (uncommitted, noch ungetestet): PTT ueber
  CM108-GPIO3 per HID-Report — braucht Rechte auf /dev/hidrawN.
- Betroffen: docs/cw-tx-ausbau.md (neu), docs/einkaufsliste.md,
  README.md, bin/digirig-ptt (neu).

### 0.9.6 — 2026-12-29
- QRG-Setzen stimmt jetzt den Browser-SDR automatisch ab: steht
  `CW_KIWISDR_URL` in `.env` (z.B. `http://sdr.zl2ja.org:8073`), oeffnet
  `apply_qrg()` die SDR-URL mit `?f=<khz><mode>` — Mode lsb unter 10 MHz,
  sonst usb. Gilt auch fuer die DX-Button-Uebernahme (Spot-Klick stimmt
  KiwiSDR gleich mit ab). Ohne Env-Eintrag unveraendert inaktiv.
- Betroffen: cw_decoder/gui.py, .env, README.md.

### 0.9.5 — 2026-12-29
- `dx-watch` neu: DX-Cluster-Spot-Monitor — pollt die DX-Summit-API
  (`/api/v1/spots`, stdlib urllib, keine neuen Abhaengigkeiten) und
  alarmiert bei neuen Spots eines Ziel-Rufzeichens per Terminal-Bell,
  notify-send und `logs/dx-watch.log`. Aufruf `./dx-watch [CALL] [SEK]`.
  Erster Einsatz: DK7LJ-Skedd Ueberwachung auf 40 m (Langweg).
- GUI-Sektion „Betrieb: QRG + SDR-Monitor": manuelles QRG-Eingabefeld
  (Ersatz fuer CAT) schreibt `{"kind":"qrg","freq_hz":…}`-Events ins
  JSONL — Frequenzbezug der Aufnahme bleibt so fuer Analysen erhalten.
  REC/STOP-Knopf fuer SDR-Monitor-Aufnahme: `pw-record` auf den
  Lautsprecher-Sink (Browser-SDR-Audio) → `recordings/sdr-monitor-<ts>.wav`,
  Start/Stop als `sdr_monitor_start/stop`-Events geloggt; beim
  Schliessen der GUI wird die Aufnahme sauber beendet.
  Auto-REC-Eingabefeld: `HH:MM` UTC eintragen + „armen" → Aufnahme
  startet einmalig automatisch (Sked-Vorbereitung).
- DX-Button in der Betrieb-Sektion: `dx-watch` schreibt Treffer in
  `logs/dx-watch-state.json`; die GUI pollt die Datei im 1-s-Tick und
  laesst den Button mit Rufzeichen/QRG blinken. Klick uebernimmt die
  gespottete Frequenz ins QRG-Feld, loggt sie (`qrg`-Event) und
  quittiert (`dx_spot_ack`-Event).
- GUI-State-Persistenz `logs/gui-state.json`: QRG, Auto-REC-Uhrzeit und
  gearter Zielzeitpunkt ueberleben cw-live-Neustarts.
- `CWPipeline.log_event(kind, **data)` neu: Freitext-Events ins JSONL
  + GUI-Queue (bisher schrieben nur Decoder-Threads direkt).
- Bugfix ft8-Thread nach Suspend/Resume: `_ft8_loop` wartete ewig
  (futex) auf Slot-Daten aus der Schlafphase — FT8-Dekodierung blieb
  tot bis zum Neustart. Slots, die >Slot-Dauer in der Vergangenheit
  liegen, werden jetzt uebersprungen (wake erkennt verspaetete Slots).
- Betroffen: dx-watch (neu), cw_decoder/gui.py, cw_decoder/pipeline.py.

### 0.9.4 — 2026-12-29
- Betriebswissen: erster VHF-Empfangsnachweis — ZL2WHO/B (144,271 MHz,
  Manawatu-Beacon Wharite) mit CW-Ident `DE ZL2WHO/B` mehrfach dekodiert;
  Beacon-Zyklus = Ident-Bursts + Traeger-Pausen (Analysefenster >60 s waehlen).
  Digirig-Revision physisch bestaetigt: rev. 1.9 mit USB-C (nicht per Software
  auslesbar — generischer CM108B, vid:pid 0d8c:0012).
- Betroffen: AGENTS.md.

### 0.9.3 — 2026-12-29
- APRS-RX integriert: kompletter 1200-Baud-AFSK/AX.25-Decoder in stdlib+numpy
  (`cw_decoder/aprs.py`) — FM-Diskriminator (Verzoegerungs-Produkt), IIR-TP,
  digitale-PLL-Bitslicer, NRZI, HDLC-Framesync (0x7E/De-Stuffing/FCS X.25),
  AX.25-Adresspfad, APRS-Parser (Position unkomprimiert, Status, Message,
  Object, Mic-E/Telemetry als Roh-Typen). Dekodierte Pakete landen als
  `aprs`-Events im JSONL-Protokoll (src/dst/via/type/lat/lon/text).
- Neuer Pipeline-Thread `_aprs_loop` speist den Ringpuffer kontinuierlich in
  den Demod — laeuft stumm mit, findet nur was wenn das Geraet auf dem
  APRS-Kanal steht (ZL: 144.640 MHz FM-N). Abschaltbar per `--no-aprs` bzw.
  `CW_APRS=off`.
- Selbsttest: `python3 -m cw_decoder.aprs` synthetisiert+dekodiert 4 Frames;
  getestete Schwelle ~10 dB SNR (5/5 @ 15 dB, 4/5 @ 10 dB).
- Betroffen: cw_decoder/aprs.py (neu), cw_decoder/pipeline.py,
  cw_decoder/__main__.py, cw-live, AGENTS.md.

### 0.9.2 — 2026-12-29
- `cw-watchdog` neu: Shell-Watchdog, der cw-live und cw-web alle 30 s prueft
  und bei Absturz (Suspend/Resume, SIGBUS, Freezer) automatisch neu startet.
  Restart-Storm-Schutz: 3 Schnellfehler (<60 s Laufzeit) -> 5 min Pause.
  Log: logs/watchdog.log. Start: `nohup ./cw-watchdog >> logs/watchdog.log 2>&1 &`.
- Datenschutz vor dem ersten GitHub-Push bereinigt: decoded/ + logs/ neu in
  .gitignore (Pfade + dist_km erlaubten Standort-Triangulation), konkrete
  km-Distanzen aus AGENTS.md/docs entfernt, /home/fabian-Buildpfade aus
  bin/morse + morse_rs.so gepatcht, Regel 11 (AI-Markierung) neu.
- Erster GitHub-Push: Wlanfr3ak/DL9FHX-Ham-Radio-Dashboard-DIY.
- Betroffen: cw-watchdog (neu), .gitignore, AGENTS.md, README.md,
  docs/bericht-2026-12-27.md, bin/morse, vendor/morse_rs/_native.abi3.so.

### 0.9.1 — 2026-12-29
- Bugfix Webkarte in normalen Browsern: `fitCanvas()` lief bisher nur beim
  `resize`-Event — beim ersten Laden blieb der Canvas-Backing-Store auf dem
  Default 300×150 waehrend das CSS ihn streckte: Karte sah kaputt aus und
  Zoom wirkte nicht. Jetzt initialer Aufruf beim Start + beim `load`-Event.
- Bugfix Klick-nach-Drag: das `moved`-Flag starb mit `drag` beim mouseup —
  ein Pan endete mit einem Click, der das Popup oeffnete/schloss. Eigenes
  `dragged`-Flag unterdrueckt jetzt den auf den Drag folgenden Klick.
- Betroffen: cw_decoder/web.py.

### 0.9.0 — 2026-12-29
- Interaktive Empfangskarte in der Web-Ansicht: das bisherige serverseitig
  gerenderte matplotlib-PNG wird durch ein Browser-Canvas ersetzt —
  verschiebbar per Ziehen, zoombar per Mausrad um den Zeigerpunkt,
  Gradnetz mit zoomabhaengiger Schrittweite (30°/10°/5°).
- Tag/Nacht-Ansicht („Grayline"): Nachtseite dunkel eingefaerbt,
  Daemmerungsband (Sonnenhoehe −6..0°) als violette Zone dazwischen,
  Sonnenstandspunkt als gelber Marker — alles live aus NOAA-Naeherung im
  Browser gerechnet, Redraw alle 60 s; abschaltbar per Checkbox.
- Klickbare Stationspunkte: Klick auf einen Marker oeffnet ein Popup mit
  Entity, Telegrammanzahl, bestem SNR, Entfernung vom eigenen Standort und
  den Top-6-Rufzeichen des Entities. Legende jetzt einklappbar (ℹ-Knopf,
  versperrt die Ansicht nicht mehr). „⊙ Standort"-Knopf zentriert die Karte.
- Neue Endpunkte: `/api/map.json` (aggregierte Entities mit Feinortungs-
  Koordinaten + QSO-Paare + Top-Calls), `/api/world.json` (Kuesten/Grenzen).
  `/api/map.png` bleibt als statischer Export-Endpunkt erhalten.
- `vendor/cty/world.json` (1 MB, committbar): NaturalEarth-50m-Kuestenlinien
  und Landesgrenzen als kompaktes JSON — erzeugt einmalig per
  `scripts/build_world_json.py` (reines-stdlib-Shapefile-Parsing) aus dem
  lokalen cartopy-Cache. Public-Domain-Daten, keine Personendaten.
- Betroffen: cw_decoder/web.py, scripts/build_world_json.py (neu),
  vendor/cty/world.json (neu), README.md.

### 0.8.0 — 2026-12-29
- Zehn weitere Feinortungs-Laender (alle offline, oeffentliche Register,
  gleiches Muster: register -> ort -> geonames-koordinate, gitignoriert,
  nur call/ort/lat/lon — keine namen/adressen):
  - Frankreich: scripts/build_fr_qth.py — RAF-Annuaire (PDF aus ANFR-datei,
    pdftotext -layout, ort+PLZ -> Geonames FR): 11.447 calls
  - Oesterreich: scripts/build_at_qth.py — FMB-Rufzeichenliste PDF
    (standort = PLZ+ort, opt-out *-*-* uebersprungen): 5.722 calls
  - Polen: scripts/build_pl_qth.py — UKE amator-register CSV: 15.837 calls
  - Kanada: scripts/build_ca_qth.py — ISED amateur_delim.zip
    (stadt+provinz+PLZ, FSA-zentroide): 90.442 calls
  - Norwegen: scripts/build_no_qth.py — NKOM-CSV (cp865!), inkl.
    Svalbard/Jan-Mayen via SJ-geonames: 6.592 calls
  - Brasilien: scripts/build_br_qth.py — Anatel Estacoes_Radioamador.csv
    (municipio+UF -> geonames admin1): 31.859 calls
  - Argentinien: scripts/build_lu_qth.py — ENACOM-XLSX
    (localidad+provincia, stdlib zipfile/XML): 17.137 calls
  - Spanien: scripts/build_ea_qth.py — URE community call-history
    (kein offizielles register; indicativo->provincia, ISO-3166-2:ES
    auf geonames-admin2; deckt auch Kanaren/Balearen/Ceuta-Melilla ab):
    25.234 calls
  - Rumaenien: scripts/build_yo_qth.py — ANCOM-Callbook-XLSX
    (localitate, stdlib-XLSX-parsing): 3.367 calls
  - Ungarn: scripts/build_ha_qth.py — NMHH hívójelkönyv
    (SpreadsheetML-2003-XML, ISO-8859-2): 3.176 calls
  - Ecuador: scripts/build_hc_qth.py — ARCOTEL-XLSX (provinz-hauptstadt):
    856 calls
- geo.py: _LOCAL_QTH_FILES um alle neuen entities erweitert; Svalbard und
  Jan Mayen mappen auf no-qth.json (JW/JX-stationen stehen im NKOM-register).
- Fuenf weitere laender + sieben regionen-schemata (runde 2):
  - Chile: scripts/build_ce_qth.py — SUBTEL-PDF lizenzliste
    (region+comuna, insel-overrides CE0Y/CE0Z): 4.854 calls
  - Tschechien: scripts/build_ok_qth.py — callbookOK.xls community
    (ok1vei.com, 6-stelliger locator bevorzugt, silent-key-filter): 3.043
  - Russland: scripts/build_ru_qth.py — GRChZ-snapshot ruqrz.com
    (STAND 06/2020, teils veraltet; stadt/oblast): 18.898 calls —
    ersetzt die grobe ru-regions-foederationskreis-tabelle wo ein call
    enthalten ist (regions bleibt fallback)
  - Serbien: scripts/build_yu_qth.py — SRS/ratel-callbook HTML: 3.279
  - Kroatien: scripts/build_9a_qth.py — HRS-callbook HTML
    (deckt nicht alle lizenzen ab): 1.169
  - Regionen-schemata (committed, keine personendaten — analog
    ru-regions.json): ua (oblast via suffix), kz (oblast), cx
    (departamento via 1. suffix-buchstabe, URSEC-reglamento), by (oblast
    via ziffer), ez (welayat), kr (call-area), cn (CRAC-provinzgruppe
    via ziffer, ~300 km) — geo.py: ru_region() -> generisches
    region_ref() mit _REGION_RULES-registry (modi digit/suffix)
- scripts/reannotate_ft8.py (neu): annotiert decoded/ft8-log-*.txt
  rückwirkend mit aktueller orts-datenbank neu (--dry fuer statistik).
- Neue build-abhaengigkeit: xls2csv (catdoc) fuer legacy-.xls-quellen —
  wie pdftotext ein externes system-tool, keine python-dep.
- GitHub-rezept (datenbanken selbst regenerieren, keine personenbezogenen
  daten im repo): scripts/qth-sources.json als committetes quellen-manifest
  (url+typ+hinweise je land) + scripts/rebuild_qth.py als orchestrator
  (geonames -> downloads -> pdftotext/unzip -> builder; manuelle quellen
  werden mit landing-url aufgelistet). .gitignore nutzt jetzt wildcard
  vendor/cty/*-qth.json — jede neue tabelle ist automatisch abgedeckt.
- Regel 10 neu + abschnitt „Feinortungs-Abdeckung": tabelle aller laender
  mit quelle/skript/treffer/genauigkeit/status — bei jeder aenderung pflegen.
- Gesamt ~1,39 Mio. lokal aufloesbare Rufzeichen — deckt die aktivsten
  empfangenen entities ab (JA/US/FR/CN*/ZL/IT*/PL/BY*/BR/EA+EA8/G*/PA*/LZ*/OE/CT*/YO/SV*/UR*/LY*/EC);
  (*) = laender ohne freie ortsliste bleiben bei entity-referenzpunkt
  (China, Italien, Belgien, England, Niederlande, Bulgarien, Griechenland,
  Ukraine, Litauen, Schweiz, Schweden, Portugal — keine offiziellen
  bulk-daten mit ort).
- Betroffen: cw_decoder/geo.py, scripts/build_{fr,at,no,ca,br,lu,yo,ha,hc,ea}_qth.py
  (alle neu), .gitignore, README.md.

### 0.7.2 — 2026-12-29
- Drei weitere Feinortungs-Laender (alle offline, oeffentliche Quellen):
  - USA: scripts/build_us_qth.py — FCC ULS l_amat.zip (HD.dat aktive
    Lizenzen + EN.dat adressen) -> call -> ZIP-zentroid via Geonames US
    (fallback bundesstaat-zentroid): 815.314 calls, gitignoriert.
  - Japan: scripts/build_ja_qth.py — offline-callbook-ja CSV
    (motobayashi.net, englisch) -> call -> ward/stadt via Geonames-JP
    (fallback praefektur-hauptstadt PPLA): 295.452 calls, gitignoriert.
  - Russland: vendor/cty/ru-regions.json (committet, reine geo-tabelle)
    — ziffer nach dem praefix = foederationskreis-zentroid fuer die
    entities European/Asiatic Russia (grob ~300-800 km, aber besser als
    landesmitte; z.b. UA9 -> Ural statt generisch Asien).
- Betroffen: cw_decoder/geo.py, scripts/build_us_qth.py (neu),
  scripts/build_ja_qth.py (neu), vendor/cty/ru-regions.json (neu),
  .gitignore, README.md.

### 0.7.1 — 2026-12-29
- Web-Ansicht loest Stationen beim LESEN der JSONL-Events neu aus dem
  Telegrammtext auf (statt der beim Dekodieren eingebetteten stations) —
  historische Events profitieren so nachtraeglich von verbesserten
  Ortsdatenbanken (DP1POL-Events von gestern zeigen jetzt Antarktis).
- describe_stations liefert je Station lat/lon der tatsaechlich genutzten
  Referenz (QRZ > Halterort > Entity-Punkt); Webkarte und QSO-km nutzen
  diese Koordinaten — Boegen zeigen nun auf echte Orte (ZL-Suburbs,
  DL-PLZ) statt Landesmitte.
- Pol-Clamp: Boegen werden bei |lat|>85 gedeckelt — Antarktis-Referenz
  (-90) erzeugte degenerierte Linien auf PlateCarree.
- ACMA-Notiz: australische Lizenzdaten (spectra_rrl.zip) wegen
  Weihnachts-Wartung offline bis 04.01.2027 — VK-Feinortung vertagt.
- Betroffen: cw_decoder/geo.py, cw_decoder/web.py.

### 0.7.0 — 2026-12-28
- Rufzeichen-Ortung verfeinert: `=CALL`-Ausnahmen aus cty.dat kamen bisher mit
  Zonen-Suffix (DP1POL(38)[67]) in entities.json und matchten nie -> jetzt
  bereinigt, DP1POL/DP0GVN/KC4/* mappen korrekt auf Antarktis statt Deutschland.
- Portable-Aufloesung in lookup_callsign: voller Call zuerst gegen Exact-Tabelle,
  dann Base; praefixfoermiges Suffix (ZL2, KP4, 9M6) gilt als Gaststandort
  (OH1ABC/ZL2 -> NZ, W1AW/KP4 -> Puerto Rico), rufzeichenfoermiges Suffix bleibt
  Operator (9M6/LA7SI -> East Malaysia). /M, /P, /MM etc. unveraendert ignoriert.
- Optionaler QRZ-Feinortung-Lookup (Regel-3-Freigabe durch User erteilt): bei
  gesetzten CW_QRZ_USER/CW_QRZ_PASS in .env wird die eingetragene Position des
  Rufzeichens einmalig per QRZ-XML-API abgefragt (stdlib urllib/ElementTree,
  keine neue Abhaengigkeit) und in vendor/cty/qrz-cache.json (gitignoriert)
  dauerhaft gecacht — Entfernung dann ab echtem QTH statt Landesmitte;
  Negativ-Treffer 7 Tage gecacht. Ohne Zugangsdaten/Netz komplett inaktiv.
- BNetzA-Feinortung deutscher Rufzeichen (offline, kein QRZ-Abo noetig):
  scripts/build_dl_qth.py parst die oeffentliche BNetzA-Rufzeichenliste
  (PDF via pdftotext) -> call: PLZ-zentroid (Geonames DE.txt), Ergebnis
  vendor/cty/dl-qth.json (gitignoriert, nur call/plz/lat/lon — keine
  Namen/Strassen, Regel 9). ~60.000 Calls mit Koordinate. Vorrang: cty-exact
  > QRZ-Cache > BNetzA-PLZ > Entity-Referenzpunkt; die Halteradresse gilt
  also z.B. fuer DP1POL NICHT (bleibt Antarktis).
- NZART-Feinortung neuseelaendischer Rufzeichen (gleiches Prinzip wie BNetzA):
  scripts/build_zl_qth.py parst das NZART Call Book per `pdftotext -tsv`
  (wort-koordinaten: groesste x-luecke trennt name von ort) -> call ->
  suburb/PLZ-zentroid (Geonames NZ.txt), Ergebnis vendor/cty/zl-qth.json
  (gitignoriert). ~5.400 ZL-Calls mit koordinate; WITHHELD-eintraege bleiben
  respektiert unverortet. geo.py verallgemeinert: _LOCAL_QTH_FILES mappt
  entity-name -> tabelle, anwendbar fuer weitere laender.
- Betroffen: cw_decoder/geo.py, scripts/build_geo.py, scripts/build_dl_qth.py
  (neu), scripts/build_zl_qth.py (neu), vendor/cty/entities.json
  (regeneriert), .gitignore, README.md.

### 0.6.1 — 2026-12-27
- `docs/bericht-2026-12-27.md`: Empfangsbericht des Tages — 5178 FT8-Telegramme,
  78 Entities auf 20 m + 13 auf 40 m, Grayline-EU-Fenster bestaetigt,
  CW-Fragmente (HA8LNN/R9MM), SSB-Runde 7090 kHz; Band-Zuordnung nach
  bekanntem Umstieg (kein CAT).
- Betroffen: docs/bericht-2026-12-27.md.

### 0.6.0 — 2026-12-27
- Akkustand in GUI + Ereignislog: `battery`-Events alle 30 s ins JSONL
  (percent/status aus /sys/class/power_supply) — ermoeglicht spaetere
  Korrelation Ladezustand<->Stoerverhalten des Anker-Adapters.
  Kopfzeile zeigt Balken (▮▯), Prozent und Ladesymbol (⚡/▼/✓/■),
  orange bei <=20 %.
- Betroffen: cw_decoder/pipeline.py, cw_decoder/gui.py.

### 0.5.4 — 2026-12-27
- Bugfix GUI-Freezer: Exception in handle_event liess die after()-Kette von
  poll_events sterben -> Anzeige froh ein, Pipeline/Recording liefen weiter.
  Jetzt pro-Event try/except mit Traceback nach stderr; _update_clock prueft
  winfo_exists vor Reschedule.
- cw-live: stderr laeuft zusaetzlich nach logs/gui-stderr.log (tee) —
  bisher nach /dev/null nicht sichtbar. *.log ist bereits gitignoriert.
- Betroffen: cw_decoder/gui.py, cw-live.

### 0.5.3 — 2026-12-27
- Betriebswissen: Anker-12V→USB-C-Adapter als sauberes Netzteil vermessen
  (Akku-vs-Anker-Vergleich im Mitschnitt, kein Wanderstörer, Rauschboden
  identisch); Ein-Netzteil-Plan via MP3090 bestaetigt.
- Betroffen: AGENTS.md.

### 0.5.2 — 2026-12-27
- GUI: alle grossen Bereiche einklappbar (Collapsible mit [-]/[+]-Knopf):
  Eingangspegel, Decoder, Bandscan, FT8; Fensterhoehe passt sich an.
- GUI-Uhr: zweite Zeile nutzt Anzeige-Zone `CW_CLOCK_TZ` aus `.env`
  (sonst System-TZ) — Systemzeit/Log-Zeitstempel bleiben unveraendert;
  Format 24 h.
- Betroffen: cw_decoder/gui.py, .env (CW_CLOCK_TZ).

### 0.5.1 — 2026-12-27
- GUI: Uhr in der Kopfzeile — UTC + Ortszeit (mit TZ-Kuerzel) gross,
  beide Daten klein darunter; 1-s-Refresh via root.after.
- Betroffen: cw_decoder/gui.py.

### 0.5.0 — 2026-12-27
- Webkarte: QSO-Pfade Station↔Station als violette Grosskreis-Boegen
  (Linienstaerke = Anzahl Telegramme des Paars, Alpha = bester SNR);
  eigene Empfangsboegen jetzt gepunktet/duenner zur Unterscheidung;
  Legende eingebaut. Neue Tabellenspalte „QSO-km" (Grosskreis-Distanz
  der beiden QSO-Partner, Entity-Referenzpunkte). Entities-DB gecacht.
- Betroffen: cw_decoder/web.py.

### 0.4.4 — 2026-12-27
- Zweisprachige Doku komplett: `docs/shopping-list.md` (EN-Pendant zur
  Einkaufsliste), `docs/bauanleitung-entstoerung.md` (DE) +
  `docs/ferrite-build-guide.md` (EN) — Schritt-fuer-Schritt-Checkliste mit
  Messprotokoll (je Schritt >=5 min Aufnahme, Uhrzeit notieren, Zeitstempel
  = Messfenster), Anker-Adapter-Tausch als Schritt 1, AC-Zuleitung ergaenzt.
- Betroffen: docs/einkaufsliste.md, docs/shopping-list.md,
  docs/bauanleitung-entstoerung.md, docs/ferrite-build-guide.md.

### 0.4.3 — 2026-12-27
- `docs/einkaufsliste.md` vollstaendig pro Kabel strukturiert: 230-V-AC-Zuleitung,
  DC-Wege Netzteil->FT-897/Tuner, Anker-Adapter-Ein-/Ausgang (Ein-Netzteil-Plan),
  USB-A/USB-C, 3,5-mm-AF, Koax; Stueckliste (5x U25 etc.), Messreihenfolge
  „nie zwei Aenderungen gleichzeitig", Vermerk Masseverbindung bleibt.
- Betroffen: docs/einkaufsliste.md.

### 0.4.2 — 2026-12-27
- `docs/einkaufsliste.md` neu: Ferrit-/Zubehoer-Einkaufsliste als eigene,
  zu pflegende Datei (Ugly-Balun-Status, Messreihenfolge, Daheim-Teile).
- Betroffen: docs/einkaufsliste.md (neu).

### 0.4.1 — 2026-12-27
- Empfangskarte der Web-Ansicht auf klassische Weltkarten-Projektion
  (PlateCarree) umgestellt: Gradnetz mit Beschriftung, Grosskreis-Boegen zum
  eigenen Standort statt Distanzringen; Standardansicht wie uebliche Weltkarten.
- Betroffen: cw_decoder/web.py, README.md.

### 0.4.0 — 2026-12-27
- Lokale Web-Ansicht (`./cw-web`, nur 127.0.0.1, stdlib-http.server — keine neuen
  Abhaengigkeiten): FT8-Telegrammliste mit Flaggen/Laendern/Entfernungen,
  Zeitraumfilter (datetime-inputs + presets) und Auto-Aktualisierung;
  azimutal-aequidistante Empfangskarte um den eigenen Standort, serverseitig mit
  matplotlib/cartopy gerendert (NaturalEarth-Daten seit 23.12. lokal gecacht —
  offline lauffaehig). Browser rendert echte Flaggen-Emoji (loest die
  Tk-Einschraenkung des GUI-Panes).
- Datenquelle sind die JSONL-Ereignisprotokolle in `decoded/` — historische
  Sessions sind damit ebenso durchsuchbar wie die laufende.
- Betroffen: cw_decoder/web.py (neu), cw-web (neu), README.md.

### 0.3.0 — 2026-12-27
- FT8-Pane zeigt Land/Flagge/Entfernung je Rufzeichen: Badge `[ISO2 dist km]` inline
  im Telegramm (Tk kann keine Flaggen-Emoji rendern — Badge stattdessen); echte
  Flaggen-Emoji + Land + Entfernung im ft8-Textlog.
- Datenbasis: `vendor/cty/entities.json` — verschmolzen aus AD1C cty.dat
  (Prefixe, Referenzkoordinaten) und k0swe/dxcc-json/ARRL (ISO-3166, Flaggen);
  Generatorskript `scripts/build_geo.py`; laengster-Prefix-Matching mit
  Exact-Callsign-Tabelle; Maidenhead-Locators werden nicht als Rufzeichen gewertet.
- Standort kommt als Parameter `--qth-lat/--qth-lon` bzw. ueber gitignorierte `.env`
  (`CW_QTH_LAT`/`CW_QTH_LON`, cw-live sourced .env seit dieser Version). Regel 9:
  kein Standort in committeten Dateien; README dokumentiert nur den Mechanismus.
- Verifikation: A33AA -> Tonga reproduziert die Referenzmessung vom 23.12.
- Betroffen: cw_decoder/geo.py (neu), cw_decoder/ft8.py, cw_decoder/gui.py,
  cw_decoder/pipeline.py, cw_decoder/__main__.py, cw-live, scripts/build_geo.py (neu),
  vendor/cty/ (neu), README.md.

### 0.2.0 — 2026-12-27
- FT8-Slot-Dekodierung integriert: wanduhrgenaue 15-s-Slots aus dem Ringpuffer
  (capture_epoch0-Anker), Resampling auf 12 kHz, Dekodierung ueber das vendored
  ft8_lib-Binary `decode_ft8`; Treffer als GUI-Pane (SNR-farbcodiert) und als
  lesbares Log `decoded/ft8-log-<stamp>.txt`. NTP-Synchronisation wird beim Start
  geprueft (Warnung bei Asynchronitaet). Abschaltbar per `--no-ft8` bzw. `CW_FT8=off`.
- ft8_lib (MIT, K. Goba) als zweite akzeptierte vendored Ausnahme in `vendor/ft8_lib/`
  (Quelltext ohne die 23-MB-Testdaten); Build-Artefakte in `.gitignore`, Binary wird
  bei Bedarf automatisch per `make decode_ft8` gebaut (braucht gcc).
- Betroffen: cw_decoder/ft8.py (neu), cw_decoder/pipeline.py, cw_decoder/gui.py,
  cw_decoder/__main__.py, cw-live, vendor/ft8_lib/ (neu), .gitignore, README.md.

### 0.1.0 — 2026-12-23
- Initialer dokumentierter Stand: Dual-Decoder-Live-GUI (`cw-live`), Aufnahmepipeline
  (pw-record → ffmpeg/FLAC), Bandscan-Pane, morse-rs-Anbindung (vendored).
- AGENTS.md nach Vorlage Wlanfr3ak/mixed-scripts restrukturiert.
- Betroffen: AGENTS.md; keine Codeänderung.

---

## Betriebswissen (Stand 23.12.2026)

### Station/Hardware
- FT-897 + Digirig (C-Media USB), PipeWire-Quelle:
  `alsa_input.usb-C-Media_Electronics_Inc._USB_Audio_Device-00.mono-fallback` (Gain 32, AGC off)
- Antenne: 21 m EFHW (multiband-resonant 40/20/15/10)
- CAT aktuell nicht verfügbar (Kabel nicht am Standort) — QRG/Mode nicht automatisch bekannt;
  Nachrüstung geplant, danach QRG/Mode in Session-Metadaten schreiben.

### Störungslage — wichtigste Projekterkenntnis
1. **Notebook-NETZTEIL ist die Hauptstörquelle** (23.12. kontrolliert beidseitig bewiesen):
   Abziehen → Rauschboden −5 dB, Wander-Störton (350–480 Hz) −20 dB. **Beim Hören Akkubetrieb!**
   Perspektivisch: Ferritklammern aufs Netzteilkabel, Netzteil mit Schutzkontakt, räumliche Trennung.
   **Update 27.12.: Anker 12V→USB-C-PD-Adapter (>100 W) am MP3090 vermessen — SAUBER:**
   Rauschboden identisch zu Akku (−29 dBFS), kein Wanderstörer (350–600 Hz nur Rausch-Peak ~+1 dB),
   Impulsrate ankerunabhängig (Sferics-/Hauslärm-dominiert, 20–3800/60 s schwankend).
   → Ein-Netzteil-Setup über MP3090 empfohlener Pfad; Ferrit am 12-V-Eingang dennoch geplant
   (Schaltrauschen in die gemeinsame Schiene).
2. **Exakte Systemtöne 1000,0000/2000,0000/375/240 Hz** = digitale Artefakte (USB-Framerate/Codec),
   netzteilunabhängig — vermutlich durch die Aufnahmeaktivität selbst. Offen: Ferrit/USB-Isolator.
3. **Impulsgewitter** breitbandig, Quelle unbekannt (nicht Netzteil, kein 50-Hz-Kamm).
   NB am Funkgerät dagegen noch testen.
4. Touchpad/CPU-Last erzeugt zusätzliche Störungen (VRM-Signatur, lastabhängig wandernd).
5. Post-hoc-DSP kann den wandernden/splatternden Störer NICHT entfernen (4 Ansätze bewiesen gescheitert).
   Ausnahme: saubere Dauertöne per synchroner Subtraktion >100 dB unterdrückbar (Technik vorhanden).

### Funkgerät/PC-Einstellungen
- **DNR/DNF AUS** für Aufnahmen/Dekodierung — DNR schönt Rauschen und frisst schwache Signale.
- **Digirig darf NICHT Standard-Audioausgabe sein** (war es, korrigiert 23.12.) — sonst Systemklänge im TX-Pfad.
- CPU-Profil „powersave" auf Akku drosselt auf ~1,7 GHz → GUI ruckelt.
  Tradeoff: höhere Taktprofile können VRM-Störungen erhöhen — abwägen, ggf. Pufferung verbessern.

### Verifizierte Empfänge (Beweis, dass die Kette funktioniert)
- 22.12. 40m abends: ZL3XDJ CQ, Ragchew-Fragmente; Skimmer-Referenz LU5UMB/VK4PRH.
- 23.12. 20m mittags (FT8, decode_ft8): A33AA Tonga, VK4JBY/VK2NRO/VK4KTW Australien.
- 23.12. 40m abends: ZL2AUA (25–27 dB), ZL2MY, ZL3AA im QSO mit SM4MTI (Schweden, Grayline);
  SM4MTI selbst mit 28,5 dB. Grayline-Fenster ZL-Abend/EU-Morgen ca. 30–60 min.
- 29.12. 2m: **ZL2WHO/B auf 144,271 MHz** (Manawatu-Beacon, Wharite) — CW-Ident
  `DE ZL2WHO/B` mehrfach dekodiert; erster VHF-Nachweis der gesamten Kette.
  Beacon-Zyklus = CW-Ident-Bursts + Dauertraeger-/Pausenphasen (bei Analyse
  Fenster >60 s nehmen, sonst faengt man nur eine Pause!). Haus-Referenzsignal
  auf 2 m. Digirig-Hardware bestaetigt: **rev. 1.9 (USB-C)** — softwareseitig
  nicht auslesbar (generischer CM108B, vid:pid 0d8c:0012, keine Seriennummer).

### Werkzeuge/Workflows
- Aufnahme: `pw-record --target <quelle> --raw --format s16 --rate 48000 --channels 1 - |
  ffmpeg -f s16le -ar 48000 -ac 1 -i - -c:a flac recordings/cw-<ts>.flac`
  Finalisieren mit SIGINT (niemals hart killen).
- Offline-Scan: `morse_rs.decode_channels` in 20–35-s-Fenstern auf 8-kHz-resampletem Material.
- FT8-Verifikation: ft8_lib (in /tmp — flüchtig!) `decode_ft8` auf slotgenaue 15-s-12kHz-WAVs.
- Externe Live-Referenzen: PSKReporter XML (`retrieve.pskreporter.info/query?receiverCallsign=XX`), RBN.
- Analyseskripte: `analysis/` (mine_callsigns.py, make_map.py, archive-scan*.jsonl).

### morse-rs Eigenheiten (Artefakt-Muster)
- Störer erzeugen Ghost-Kanäle: 49–60 WPM + hoher Misfit + Textmüll → als Artefakt werten.
- Echte CW: 11–28 WPM, Misfit <0,05, Fragmente mit CQ/DE/RST/73/QSB-Struktur.
- SNR-Werte sind relativ zueinander, nicht absolut kalibriert.

---

## Feinortungs-Abdeckung (Regel 10 — bei jeder Änderung pflegen!)

Status der call->ort-Tabellen (`vendor/cty/*-qth.json`, alle gitignoriert,
nur call/ort/lat/lon — keine namen/adressen). Vorrang je lookup:
cty-exact > QRZ-cache > ländertabelle > entity-referenzpunkt.

### ✅ Eingebaut (21 entities, ~1,42 Mio. calls)

| entity | quelle | skript | calls | genauigkeit |
|---|---|---|---|---|
| Fed. Rep. of Germany | BNetzA-Rufzeichenliste (PDF) | build_dl_qth.py | 60.008 | PLZ |
| United States | FCC ULS l_amat.zip | build_us_qth.py | 815.314 | ZIP/Bundesstaat |
| Japan | offline-callbook-ja CSV (motobayashi.net) | build_ja_qth.py | 295.452 | Stadt/Ward |
| Canada | ISED amateur_delim.zip | build_ca_qth.py | 90.442 | PLZ/Stadt |
| Brazil | Anatel Estacoes_Radioamador | build_br_qth.py | 31.859 | Municipio+UF |
| Spain (+Canary Is., Balearic, Ceuta&Melilla) | URE call-history (community!) | build_ea_qth.py | 25.234 | Provinz |
| Asiatic/European Russia | GRChZ-snapshot ruqrz.com (stand 06/2020!) | build_ru_qth.py | 18.898 | Stadt/Oblast |
| Argentina | ENACOM XLSX | build_lu_qth.py | 17.137 | Localidad |
| Poland | UKE amator-register | build_pl_qth.py | 15.837 | Ort |
| France | RAF-Annuaire (ANFR-daten, PDF) | build_fr_qth.py | 11.447 | Ort |
| Norway (+Svalbard, Jan Mayen) | NKOM-CSV | build_no_qth.py | 6.592 | Poststed |
| Austria | FMB-Rufzeichenliste (PDF) | build_at_qth.py | 5.722 | PLZ+Ort |
| New Zealand | NZART Call Book (PDF) | build_zl_qth.py | 5.354 | Suburb |
| Chile (+Osterinsel, J.Fernandez) | SUBTEL-lizenzliste (PDF) | build_ce_qth.py | 4.854 | Comuna |
| Romania | ANCOM-Callbook XLSX | build_yo_qth.py | 3.367 | Localitate |
| Serbia | SRS/ratel-callbook (HTML) | build_yu_qth.py | 3.279 | Mesto |
| Hungary | NMHH hívójelkönyv (XML) | build_ha_qth.py | 3.176 | Település |
| Czech Republic | callbookOK.xls (community) | build_ok_qth.py | 3.043 | Locator/Ort |
| Croatia | HRS-callbook (HTML) | build_9a_qth.py | 1.169 | PLZ-Ort |
| Ecuador | ARCOTEL XLSX | build_hc_qth.py | 856 | Provinz |

### ⚠️ Regionen-schemata (committed, kein register nötig)

| entity | datei | regel | genauigkeit |
|---|---|---|---|
| Ukraine | vendor/cty/ua-regions.json | suffix-buchstabe -> oblast | ~50–150 km |
| Kazakhstan | vendor/cty/kz-regions.json | suffix/ziffer -> oblast | ~100–300 km |
| Uruguay | vendor/cty/cx-regions.json | 1. suffix-buchstabe -> departamento | ~50–150 km |
| Belarus | vendor/cty/by-regions.json | ziffer -> oblast | ~50–150 km |
| Turkmenistan | vendor/cty/ez-regions.json | ziffer -> welayat | ~100–300 km |
| Rep. of Korea | vendor/cty/kr-regions.json | ziffer -> call-area-stadt | ~100 km |
| China | vendor/cty/cn-regions.json | ziffer -> provinzgruppe (CRAC-plan) | ~300 km |
| Russia (fallback) | vendor/cty/ru-regions.json | ziffer -> foederationskreis | ~300–800 km |

### ⏳ Geplant / blockiert

| entity | grund |
|---|---|
| Australia | ACMA spectra_rrl.zip offline bis 04.01.2027 08:00 (weihnachts-wartung); danach build_vk_qth.py |

### ❌ Keine bulk-quelle mit ort (recherche verifiziert 29.12.2026)

Italy (MIMIT nur login), Belgium (BIPT explizit keine liste), England/UK
(ofcom-CSV ohne orte), Netherlands (roepletterlijst 2016 eingestellt;
snapshot hamnieuws nur calls ohne orte), Switzerland (BAKOM nur eigene
abfrage), Sweden (SSA nur web-einzelabfrage), Greece (EETT keine liste),
Bulgaria (CRC + lz1pka nur call/klasse/name), Lithuania (RRT nur
gueltigkeit), Portugal (ANACOM nur landesteil), Finland (traficom nur
gueltigkeit), Slovenia (AKOS nur call/klasse), Thailand (NBTC nur
einzel-abfrage), Kyrgyzstan (nichts), Philippines (nur fragmentarisch).

### Notizen
- „Keine quelle"-Länder bleiben auf entity-referenzpunkt (landesmitte) —
  dorthin hilft perspektivisch nur QRZ-cache (on-demand, braucht abo) oder
  community-dateien mit disclaimer im skript.
- Nach rebuild einer tabelle: `scripts/reannotate_ft8.py` annotiert alle
  decoded/ft8-log-*.txt rückwirkend neu (web-ansicht loest ohnehin beim
  lesen neu auf; das skript aktualisiert die textlogs).
- `scripts/qth-sources.json` (committet) ist das manifest aller quellen;
  `scripts/rebuild_qth.py` regeneriert daraus den kompletten bestand —
  bei neuem land immer manifest-eintrag + builder + registry + diese
  tabelle aktualisieren. gitignore-deckung: `vendor/cty/*-qth.json`
  wildcard faengt jedes neue ergebnis automatisch ab.
- Build-werkzeuge neben python3-stdlib: pdftotext, xls2csv (catdoc, nur
  legacy-.xls), unzip, curl. Geonames-country-dumps nach /tmp laden.
