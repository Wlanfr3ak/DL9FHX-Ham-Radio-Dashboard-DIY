# CW Decoder / Recorder für FT-897 + Digirig Mobile

> 🤖 **AI-assisted project** — entwickelt und gepflegt mit [Devin](https://devin.ai), dem autonomen Software-Agenten von Cognition. Änderungen laufen über `AGENTS.md`-Regeln; Commits, PRs und Releases tragen den Vermerk „Generated with Devin". Ein Mensch (DL9FHX) führt Aufsicht, testet am Funkgerät und entscheidet.

Kleine Linux-Pipeline für Nobara/Fedora mit PipeWire:

- liest den mono USB-Audioeingang des Digirig/CM108 nativ als `s16le` mit 48 kHz,
- schreibt parallel verlustfreie FLAC-Segmente mit Datum und Uhrzeit im Dateinamen,
- zeigt im kleinen dunklen Live-Fenster Eingangspegel, Peak-Hold, Clipping-Warnung, Gain, Decoderstatus und dekodierten Text,
- dekodiert CW standardmäßig mit zwei parallelen `morse-rs`-Instanzen: `Auto` sucht die Tonfrequenz frei und bleibt bewusst empfindlich (ungeprüft), `Lock` ist auf die FT-897-CW-Pitch (standardmäßig 700 Hz) fixiert und arbeitet mit strenger Timing-Plausibilität (`max_misfit`, Standard 0.04) als Bestätigungskanal,
- markiert fragwürdigen Text (über 45 WPM oder viele `*`-Platzhalter) hellorange, damit Störer-Buchstabensalat nicht wie echtes CW wirkt,
- analysiert parallel alle ~10 s das komplette NF-Band im Hintergrund (Bandscan): jede getastete Signalquelle wird einzeln mit Frequenz, SNR und Text aufgelistet — so werden überlagerte Stationen unterscheidbar, obwohl die Live-Decoder je nur einem Träger folgen,
- dekodiert seit 0.2.0 zusätzlich FT8: wanduhrgenaue 15-s-Slots werden aus dem Ringpuffer geschnitten, auf 12 kHz resampelt und über das vendored `ft8_lib`-Binary ausgewertet — Telegramme erscheinen SNR-farbcodiert im eigenen FT8-Pane und im Log `decoded/ft8-log-*.txt`,
- markiert Rufzeichen, Q-Codes, Prozeduren/Abkürzungen und Rapporte farblich und zeigt ihre Bedeutung an,
- schreibt zusätzlich ein vollständiges JSONL-Ereignisprotokoll je Capture-Session.

Die Aufnahme hat Vorrang. Wenn der Decoder einmal überlastet oder fehlerhaft ist, läuft die Archivierung trotzdem weiter.

![Empfangene Ausbreitung 22.–29.12.2026: 113 DXCC-Entities via FT8](docs/propagation-map.png)

*Empfangene Ausbreitung einer Woche (22.–29.12.2026): 113 DXCC-Entities, ~11.700 FT8-Telegramme — erzeugt mit `scripts/propagation_report.py`.*

## Start

```bash
cd ~/DevinDesktopProjekte/CW-Decoder-Simplified
./cw-live
```

Nur aufnehmen, ohne Dekodierung:

```bash
./cw-record-only
```

Watchdog (seit 0.9.2): startet abgestuerzte Dienste automatisch neu —
ueberwacht cw-live und cw-web alle 30 s (Suspend/Resume, SIGBUS, Freezer),
mit Restart-Storm-Schutz:

```bash
nohup ./cw-watchdog >> logs/watchdog.log 2>&1 &
```

Ohne Fenster:

```bash
./cw-live --no-gui
# oder ohne Decoder und Fenster
./cw-record-only --no-gui
```

PipeWire-Quellen anzeigen:

```bash
python3 -m cw_decoder --list-sources
```

Der Starter läuft standardmäßig im Dual-Betrieb: Der obere Decoder (`Auto`) sucht den CW-Ton frei im NF-Bereich und bleibt absichtlich empfindlich, damit mögliche Signale sichtbar werden — auch auf Kosten von Rausch-Fehllocks. Der untere (`700 Hz`) ist hart auf die FT-897-Standardpitch fixiert und zusätzlich timing-streng; er dient als Bestätigung: Was dort als sauberer Text auftaucht, ist mit hoher Wahrscheinlichkeit echtes CW nahe der Pitch-Frequenz. Fixierte Decoder tolerieren in praktischen Tests noch etwa ±50 Hz, sind aber nicht für bewusst weit verstimmte Signale gedacht.

Nützliche Varianten:

```bash
CW_LOCK_FREQ=600 ./cw-live   # Dual-Betrieb, Lock auf 600 statt 700 Hz
CW_DUAL=off ./cw-live        # nur freie automatische Suche
CW_DUAL=off CW_FREQ=700 ./cw-live   # nur ein hart fixierter Decoder
CW_MAX_MISFIT=0.06 ./cw-live # Lock-Kanal weniger streng für unruhig getastetes CW
CW_AUTO_MAX_MISFIT=0.04 ./cw-live   # auch den Auto-Kanal streng filtern
CW_SUSPICIOUS_WPM=0 ./cw-live       # WPM-basierte Fragwürdig-Markierung abschalten
```

Die Digirig-Quelle wird normalerweise automatisch gefunden. Bei Bedarf:

```bash
./cw-live --source alsa_input.usb-C-Media_Electronics_Inc._USB_Audio_Device-00.mono-fallback
```

## Dateien

### Audioarchive

```text
recordings/cw-2026-12-22_08-35-14.flac
```

- neues Segment standardmäßig alle 30 Minuten,
- Dateiname ist lokale Startzeit des Segments,
- FLAC ist verlustfrei: Nach Dekodierung sind die Samples bitidentisch zum aufgenommenen 16-Bit/48-kHz-PCM,
- jedes Segment wird als eigener ffmpeg-Prozess abgeschlossen, damit Laufzeit und Header korrekt sind.

Wichtig: Breitbandiges Empfängerrauschen ist zufällig und daher kaum kompressibel. Bei starkem Bandrauschen werden FLAC-Dateien deshalb nicht dramatisch kleiner als PCM. Das ist kein Fehler; FLAC ist hier die effizienteste verlustfreie Form. Größenordnung aktuell etwa 100–150 MiB pro Stunde, abhängig vom Rauschen.

### Dekoderdaten

```text
decoded/cw-text-YYYY-MM-DD_HH-MM-SS-auto.txt
decoded/cw-text-YYYY-MM-DD_HH-MM-SS-lock.txt
decoded/cw-events-YYYY-MM-DD_HH-MM-SS.jsonl
```

Im Dual-Betrieb gibt es eine Textdatei pro Decoderinstanz. `cw-events` enthält alle Stream-Ereignisse beider Instanzen gemeinsam; das Feld `decoder_id` unterscheidet sie. Jedes Ereignis enthält je nach Typ:

- `start_s` / `end_s` relativ zum Beginn des Captures,
- `wall_time` beim Empfang des Decoderereignisses,
- Tonfrequenz, WPM, SNR und Status in `meta`-Ereignissen,
- erkannte Bedeutungen von Rufzeichen, Q-Codes und Abkürzungen in `code`-Ereignissen,
- `bandscan`-Ereignisse mit der vollständigen Stationsliste jeder Nachanalyse (Frequenzen, SNR, Texte, Analysefenster) — geeignet, um nachträglich Bandbelegung und Störer zu rekonstruieren.

### FT8-Dekodierung

Das FT8-Pane dekodiert automatisch jeden vollständigen 15-s-Slot des NF-Bandes (Slotgrenzen bei :00/:15/:30/:45, wanduhrgenau). Voraussetzungen und Eigenschaften:

- **NTP-synchrone Systemuhr nötig** — FT8-Slots sind absolute Zeiten. Der Starter prüft das beim Start und warnt bei Asynchronität.
- **Funkgerät:** USB-Mode, FT8-QRG (20 m: 14074 kHz); die NF-Töne liegen dann im Passband. NB am Funkgerät für FT8 besser aus (Blanker-Aussetzer verhackstücken die kontinuierliche Modulation).
- Dekodiert wird über `vendor/ft8_lib/decode_ft8` (ft8_lib, MIT, vendored Quelltext). Das Binary wird beim ersten Start automatisch per `make` gebaut — braucht `gcc`/`make`, keine weiteren Abhängigkeiten.
- Zeilenformat im Pane/Log: Slotzeit, SNR (grün ≥ 0 dB, gelb ≥ −12 dB, orange darunter — FT8 dekodiert bis ca. −24 dB), Zeitversatz `dt`, Tonfrequenz, Telegrammtext. CRC-Fehlschläge werden verworfen.
- **Land/Entfernung je Rufzeichen (seit 0.3.0):** Erkannte Rufzeichen bekommen inline ein Badge `[ISO-Ländercode Entfernung in km]`, z. B. `JA6CPQ[JP 9279 km]`. Im Textlog `decoded/ft8-log-*.txt` stehen zusätzlich Flaggen-Emoji und Landesnamen (Tk kann im Fenster keine Flaggen-Emoji rendern, daher dort das ISO-Badge). Die Entfernung ist der Großkreis zur Referenzkoordinate des Landes (meist Landesmitte) — grobe Orientierung, keine Punktmessung.
- **Standort-Konfiguration:** Die Entfernungsanzeige braucht den eigenen Standort. Aus Datenschutzgründen gehört er niemals in Repo-Dateien — er steht in der gitignorierten `.env` im Projektverzeichnis:

  ```bash
  CW_QTH_LAT=-12.34
  CW_QTH_LON=56.78
  ```

  Alternativ direkt per CLI: `./cw-live --qth-lat -12.34 --qth-lon 56.78`. Ohne Standort zeigen die Badges nur das Land.
- Datenbasis der Länderzuordnung: `vendor/cty/entities.json`, verschmolzen aus der AD1C-cty.dat (Prefixe, Referenzkoordinaten, Spezial-Rufzeichen-Ausnahmen) und der ARRL-DXCC-Liste via k0swe/dxcc-json (ISO-Codes, Flaggen); regenerierbar mit `scripts/build_geo.py`. Ausnahmen (`=CALL` in cty.dat) schlagen Präfixe — `DP1POL` zählt damit zur Antarktis, nicht zu Deutschland. Portable-Schreibweisen werden aufgelöst: ein präfixförmiges Suffix gilt als Gaststandort (`OH1ABC/ZL2` → Neuseeland), ein rufzeichenförmiges Suffix als Operator (`9M6/LA7SI` → Ost-Malaysia).
- BNetzA-Feinortung deutscher Rufzeichen (seit 0.7.0): `scripts/build_dl_qth.py` wertet die freie BNetzA-Rufzeichenliste (PDF, `pdftotext`-Rohmodus) aus und bildet jedes deutsche Rufzeichen auf das PLZ-Zentroid des Inhabers ab (Geonames-Tabelle) — Ergebnis `vendor/cty/dl-qth.json` (gitignoriert; nur Call→PLZ→Koordinate, keine Namen/Adressen). Damit sitzt die Entfernungsanzeige für ~60.000 DL-Calls auf PLZ-Genauigkeit statt Landesmitte. Vorrang bleibt bei cty-Ausnahmen (DP1POL = Antarktis) und dem QRZ-Cache.
- ZL-Feinortung (seit 0.7.0): `scripts/build_zl_qth.py` wertet das NZART Call Book aus (PDF → `pdftotext -tsv` mit Wort-Koordinaten) und bildet ~5.400 ZL-Calls auf Suburb/PLZ-Zentroide ab (`vendor/cty/zl-qth.json`, gitignoriert; `WITHHELD`-Einträge bleiben unverortet). Prinzip ist je Land erweiterbar.
- Weitere Feinortungen (seit 0.7.2): **USA** via FCC-ULS-Lizenzdatenbank (`build_us_qth.py`, ZIP-Zentroid → ~815k Calls) und **Japan** via japanisches Offline-Callbook (`build_ja_qth.py`, Stadt/Ward → ~295k Calls); **Russland** grob per Föderationskreis-Tabelle (`vendor/cty/ru-regions.json`). Australien folgt, sobald ACMA nach der Weihnachts-Wartung wieder online ist.
- Zehn weitere Laender (seit 0.8.0): **Frankreich** (`build_fr_qth.py`, RAF-Annuaire-PDF aus ANFR-Daten → ~11,4k Calls, Ortsebene), **Oesterreich** (`build_at_qth.py`, FMB-Rufzeichenliste → ~5,7k), **Polen** (`build_pl_qth.py`, UKE-Register → ~15,8k), **Kanada** (`build_ca_qth.py`, ISED amateur_delim → ~90k), **Norwegen** (`build_no_qth.py`, NKOM-CSV inkl. Svalbard/Jan-Mayen → ~6,6k), **Brasilien** (`build_br_qth.py`, Anatel Estacoes_Radioamador, Municipio+UF → ~32k), **Argentinien** (`build_lu_qth.py`, ENACOM-XLSX → ~17k), **Rumaenien** (`build_yo_qth.py`, ANCOM-Callbook → ~3,4k), **Ungarn** (`build_ha_qth.py`, NMHH-hívójelkönyv → ~3,2k), **Ecuador** (`build_hc_qth.py`, ARCOTEL, Provinzebene → ~0,9k), **Spanien inkl. Kanaren/Balearen/Ceuta** (`build_ea_qth.py`, URE-Community-Call-History → ~25k, Provinzebene). Insgesamt ~1,39 Mio. lokal aufloesbare Rufzeichen — komplett offline, nur Call→Ort→Koordinate gespeichert (keine Namen/Adressen), alle `*-qth.json` gitignoriert.
- Runde 2 (ebenfalls 0.8.0): **Chile** (`build_ce_qth.py`, SUBTEL-PDF → ~4,9k), **Tschechien** (`build_ok_qth.py`, callbookOK-Community → ~3k, Locator-Genauigkeit), **Russland** (`build_ru_qth.py`, GRChZ-Snapshot Stand 06/2020 → ~18,9k), **Serbien** (`build_yu_qth.py`, Ratel-Callbook → ~3,3k), **Kroatien** (`build_9a_qth.py`, HRS-Callbook → ~1,2k). Zusaetzlich Regionen-Schemata ohne Register (`vendor/cty/*-regions.json`, committed): Ukraine/Kasachstan/Belarus (Oblast), Uruguay (Departamento), Turkmenistan (Welayat), Korea (Call-Area), China (Provinzgruppe ~300 km). Gesamt ~1,42 Mio. Calls + grobe Region fuer alle genannten Schemata-Laender. Laender ohne jede Quelle bleiben beim Entity-Referenzpunkt — der komplette Stand steht in der Tabelle „Feinortungs-Abdeckung" in AGENTS.md.
- Historische Logs neu annotieren: `python3 scripts/reannotate_ft8.py` schreibt die `[Land km]`-Anhaenge aller `decoded/ft8-log-*.txt` mit der aktuellen Datenbank neu (`--dry` = nur Statistik). Die Web-Ansicht loest ohnehin beim Lesen neu auf.
- **Datenbanken selbst regenerieren (GitHub-Rezept):** Das Repo enthaelt keine personenbezogenen Daten — alle `vendor/cty/*-qth.json` und `analysis/`-Rohdaten sind gitignoriert. Die komplette Beschaffungs-Methodik liegt als committetes Manifest in `scripts/qth-sources.json` (Quelle+URL+Konvertierung je Land) und wird von `python3 scripts/rebuild_qth.py` ausgefuehrt: laedt die benoetigten Geonames-Dumps, holt automatisch ziehbare Quellen, zeigt bei manuellen Quellen (BNetzA, NZART, ACMA u. a.) Landing-URL + Hinweis an und faehrt alle `build_*_qth.py`. Wer ein Land ergaenzt, schreibt nur ein weiteres `scripts/build_<xx>_qth.py` plus Manifest-Eintrag und traegt die Entity in `_LOCAL_QTH_FILES` (geo.py) ein.
- Optionaler QRZ-Feinortung (seit 0.7.0): Sind `CW_QRZ_USER`/`CW_QRZ_PASS` in `.env` gesetzt (braucht ein QRZ-XML-Abo), wird die echte eingetragene Position des Rufzeichens einmalig online abgefragt und dauerhaft in `vendor/cty/qrz-cache.json` (gitignoriert) vorgehalten — Entfernungen dann ab tatsächlichem QTH statt Landesmitte. Ohne Zugangsdaten oder Netz bleibt alles komplett offline lauffähig.
- Lesbares Log je Session: `decoded/ft8-log-YYYY-MM-DD_HH-MM-SS.txt`; maschinenlesbar stehen die Treffer zusätzlich als `ft8`-Ereignisse im JSONL-Protokoll.
- Abschalten: `--no-ft8` bzw. `CW_FT8=off ./cw-live`.

### APRS-RX (seit 0.9.3)

Ein kompletter 1200-Baud-AFSK/AX.25-Decoder (reine stdlib+numpy, `cw_decoder/aprs.py`) laeuft im Hintergrund mit: Steht das Geraet auf dem APRS-Kanal (**ZL: 144,640 MHz FM-N**), werden empfangene APRS-Pakete — Positionen, Statusmeldungen, Messages, Digipeater-Pfade — als `aprs`-Events ins JSONL-Protokoll geschrieben. Kein externes Tool (kein direwolf o.ae.) noetig; Positionspakete liefern lat/lon gleich mit. Selbsttest ohne Funkgeraet: `python3 -m cw_decoder.aprs`. Abschalten: `--no-aprs` bzw. `CW_APRS=off`.

### CW-TX-Ausbau (Doku, 0.9.7)

Zwei dokumentierte Wege vom PC zum CW-Senden: `docs/cw-tx-ausbau.md` —
Audio-CW ueber selbstgebautes Digirig-Datenkabel (empfohlen, keine
Zusatzhardware) und klassisches RTS→KEY-Keying mit Transistor an der
KEY-Buchse. Teileliste in `docs/einkaufsliste.md` ergaenzt.

### Betrieb-Sektion: QRG + SDR-Monitor (seit 0.9.5)

Die GUI hat eine einklappbare Sektion **„Betrieb: QRG + SDR-Monitor"**:

- **QRG-Feld** — solange kein CAT-Kabel am Standort ist, die aktuell am Funkgeraet eingestellte Frequenz in MHz eintragen (z.B. `7.074` oder `14.074`) und mit Enter/setzen uebernehmen. Das schreibt ein `{"kind":"qrg","freq_hz":…}`-Ereignis ins JSONL, damit spaetere Analysen wissen, welche QRG zum Audio gehoerte. Ist `CW_KIWISDR_URL` in `.env` gesetzt (z.B. ein lokaler KiwiSDR), wird der Browser-SDR beim Setzen automatisch auf die QRG abgestimmt (seit 0.9.6; Mode lsb <10 MHz, sonst usb) — gilt auch bei DX-Button-Uebernahme.
- **● REC / ■ STOP** — schneidet den Lautsprecher-Ausgang mit (PipeWire-Sink) nach `recordings/sdr-monitor-<ts>.wav`. Gedacht fuer Remote-SDR-Monitoring im Browser (KiwiSDR/OpenWebRX): beim Senden hoert man sich selbst ueber den fernen Empfaenger — Ersatz fuer den fehlenden MONI-Eingang des FT-897. Start/Stop werden als `sdr_monitor_start/stop`-Events geloggt; beim Schliessen der GUI endet die Aufnahme sauber.
- **Auto-REC ab (UTC)** — Uhrzeit `HH:MM` eintragen und „armen": die Aufnahme startet dann einmalig automatisch (z.B. vor einem Sked). Liegt die Uhrzeit in der Vergangenheit, gilt der naechste Tag.

### DX-Cluster-Spot-Monitor `dx-watch` (seit 0.9.5)

```bash
./dx-watch DK7LJ,DL9FHX 60   # Rufzeichen (kommagetrennt) + Poll-Intervall Sek.
```

Pollt die DX-Summit-API (`/api/v1/spots`, reine stdlib) und meldet neue Spots der Zielrufzeichen per Terminal-Bell, `notify-send` und `logs/dx-watch.log`. Substring-Match: `DL9FHX` faengt auch `DL9FHX/ZL` und `ZL/DL9FHX` ab. Nuetzlich fuer Skeds ohne feste QRG — sobald die Gegenstation gespottet wird, weiss man die Frequenz.

### Lokale Web-Ansicht (seit 0.4.0)

```bash
./cw-web        # laeuft auf http://127.0.0.1:8730 — nur localhost
```

Die Seite zeigt alle dekodierten FT8-Telegramme mit Flaggen-Emoji, Land und Entfernung, eine **interaktive Weltkarte** (seit 0.9.0 im Browser als Canvas gerendert — verschiebbar per Ziehen, zoombar per Mausrad um den Zeiger, mit Tag/Nacht-Grayline-Schattierung inkl. Dämmerungsband und Sonnenstand in Echtzeit, klickbaren Stationspunkten mit Entity-Details und Top-Rufzeichen, einklappbarer Legende und „⊙ Standort"-Zentrierknopf) und einen Zeitraumfilter: `von`/`bis` manuell oder per Presets (30 min / 3 h / 12 h / alles), optional mit Auto-Aktualisierung alle 15 s. Die Datenquelle sind die JSONL-Ereignisprotokolle — damit funktioniert die Ansicht auch für vergangene Sessions und ohne laufende Aufnahme. Der Server nutzt nur die Python-Standardbibliothek; die Kartenküsten kommen aus `vendor/cty/world.json` (NaturalEarth, public domain, per `scripts/build_world_json.py` aus dem cartopy-Cache erzeugt). Ein statisches PNG der Karte liefert weiterhin `/api/map.png` (matplotlib/cartopy). Der Standort kommt wie bei `cw-live` aus der gitignorierten `.env`; ohne ihn bleibt die Karte deaktiviert (die Liste funktioniert trotzdem).

### Sitzungsmetadaten

```text
logs/cw-session-YYYY-MM-DD_HH-MM-SS.json
```

Dort stehen Quelle, Samplerate, ALSA-Gain, AGC-Zustand, Programmversionen, Capture-/Archiv-/Decoder-Bytezahlen und die Liste der FLAC-Segmente. Für jedes abgeschlossene Segment werden auch `stream_start_s` und `stream_end_s` gespeichert. Dadurch können Trainingsclips später exakt aus dem richtigen Segment geschnitten werden. `decoder_detail` enthält pro Decoderinstanz die verarbeiteten PCM-Bytes, verworfenen Chunks und den zugehörigen Textlog.

## Pegel einstellen

Der CM108 im Digirig hatte hier ursprünglich maximale Capture-Verstärkung und eingeschaltete Auto Gain Control. Das erzeugte Clipping. Der Starter setzt deshalb standardmäßig:

- Mic Capture Volume: `32` von `35`,
- Auto Gain Control: `off`.

Im Fenster:

- grüner/gelber Bereich ist gewünscht,
- Peak-Hold ist die orange Linie,
- `CLIP!` bedeutet digitale Übersteuerung und die Aufnahme ist an diesen Stellen unumkehrbar verzerrt,
- mit `Gain −` / `Gain +` kann die Digirig-Verstärkung live geändert werden.

Sinnvoll sind Spitzen ungefähr zwischen `-12 dBFS` und `-6 dBFS`. Etwas leiser ist besser als clipping. Da die Aufnahme 16 Bit hat, ist auch ein sauberer Pegel bei `-20 dBFS` noch sehr gut verwendbar.

Abweichende Startwerte:

```bash
CW_GAIN=28 CW_AGC=off ./cw-live
```

Die automatische Voreinstellung überspringen:

```bash
CW_GAIN=skip CW_AGC=skip ./cw-live
```

## Live-Fenster und Kontextfarben

Im Dual-Betrieb gibt es zwei getrennte Textbereiche:

- `Auto ungeprüft`: freie Trägersuche im NF-Bereich, empfindlich — zeigt auch unsichere Kandidaten,
- `700 Hz streng` bzw. die per `CW_LOCK_FREQ` gewählte Frequenz: fester Decoder ohne Frequenzsuche und mit strengem Timing-Filter — der Bestätigungskanal.

Farben im Text:

- grün: Rufzeichen,
- violett: Q-Codes,
- gelb: Prozedurzeichen und CW-Abkürzungen,
- orange: Rapporte/Nummern,
- blau: noch nicht finalisierte Live-Zeichen,
- hellorange: fragwürdige Zeichen — entweder aus `low_confidence`-Phasen, über 45 WPM (typisch für Störer) oder in Passagen mit vielen `*`-Platzhaltern,
- weiß: finalisierte normale Zeichen.

Hellorange bedeutet also nicht zwingend „falsch“, aber „nicht vertrauenswürdig genug zum Mitloggen“. Die Schwelle für die WPM-Markierung lässt sich über `--suspicious-wpm` bzw. `CW_SUSPICIOUS_WPM` ändern (0 = aus). Mit dem Häkchen `unsichere ausblenden` verschwinden die fragwürdigen Zeichen ganz aus der Anzeige.

### Bandscan-Pane

Unter den Decoderbereichen listet der Bandscan alle getasteten Signalquellen im gesamten NF-Band — unabhängig davon, welchem Träger die Live-Decoder gerade folgen. Technisch läuft dazu alle 10 s eine Mehrkanal-Batch-Dekodierung (`morse_rs.decode_channels`) über die letzten 40 s des Ringpuffers; die Analyse kostet nur 60–130 ms CPU pro Lauf.

- Jede Zeile ist eine Signalquelle: Frequenz (cyan), SNR (grün/gelb/orange nach Stärke), decodierter Text.
- Stationen ab etwa 100 Hz Abstand werden als getrennte Zeilen aufgelöst; näher beieinander verschmelzen sie zu einer.
- Dauerträger ohne Tastung (Birdies, Netzbrummen) werden weitgehend übergangen — ein getasteter Störer erscheint dagegen zwangsläufig als Zeile, erkennbar am sinnlosen Text. Genau das ist gewollt: Man sieht, *dass* und *wo* er liegt, und echte Stationen daneben bekommen eigene Zeilen.
- Leerer Text (`—`) bei schwachen Zeilen bedeutet: Signal vorhanden, aber nicht lesbar decodierbar.
- Die Analyse ist absichtlich verzögert (Fenster plus Intervall, typisch 10–50 s alt) und nutzt das neuronale Modell — sie ergänzt die niedriglatenten Live-Decoder, ersetzt sie aber nicht.

In Tests mit Ground-Truth wurden drei gleichzeitige Stationen bei moderatem Rauschen fehlerfrei getrennt, ebenso zwei Stationen mit nur 100 Hz Abstand; ein starker Dauerstörer neben schwachem CW wurde korrekt ignoriert. Feintuning:

```bash
CW_BANDSCAN=off ./cw-live      # Bandscan abschalten
CW_SCAN_WINDOW=60 ./cw-live    # längeres Analysefenster (mehr Kontext, ältere Daten)
CW_SCAN_INTERVAL=15 ./cw-live  # seltener scannen
```

Unter jedem Textbereich stehen die zuletzt erkannten Token mit Bedeutung. Die Tokenzuordnung erfolgt über die Zeitstempel der Decoderereignisse; deshalb kann sie bei sehr starkem Timing-Chaos selten eine benachbarte Stelle treffen, ist bei normalem CW aber zuverlässig genug zur Orientierung.

## Bei starkem Bandrauschen und Störungen

Der Decoder kann nicht zaubern. Die größte Verbesserung entsteht vor dem Audiointerface, danach erst in Software:

1. **Empfänger zuerst:** Am FT-897 CW-Mode und möglichst schmale DSP-/IF-Bandbreite verwenden. Die gewünschte Station möglichst genau auf die eingestellte CW-Pitch (standardmäßig 700 Hz, Menü 027) abstimmen. Bei mehreren Stationen im NF-Durchlassbereich ist ein schmaleres Filter wirksamer als jede nachträgliche Software.
2. **Noise Blanker situativ testen:** Bei impulsiven Störungen kann er deutlich helfen; bei manchem breitbandigen Rauschen verschlechtert er die Lesbarkeit auch.
3. **Aufnahme nicht übersteuern:** Headset-Lautstärke und Aufnahmequalität sind verschiedene Ziele. Für die Aufnahme zählt nur, dass der Digirig-Eingang nicht clippt und genügend Hub über dem Quantisierungsrauschen bleibt.
4. **Dual-Ausgabe vergleichen:** Im Standardfenster zeigt `Auto` empfindlich, was frei gefunden wurde; `700 Hz` zeigt denselben Audiostream mit harter Frequenzvorgabe und strengem Timing-Filter. Wenn `Auto` bei Störungen scheinbar sinnvollen Buchstabensalat produziert, der Lock-Kanal aber `no_signal` oder nichts Plausibles zeigt, ist das meist kein echtes CW. Typisches Störer-Muster im Auto-Kanal: Dauerton, über 45 WPM, Text voller `*` — solche Passagen sind hellorange markiert.
5. **Timing-Misfit als Trennwert:** Der Lock-Kanal startet mit `max_misfit = 0.04` deutlich strenger als der morse-rs-Standard 0.14, mit dem der Auto-Kanal arbeitet. Der gemessene Dauerstörer im aktuellen Band lag bei etwa 0.077–0.20 und wird damit im strengen Kanal komplett verworfen; synthetisches CW mit 5–10 % Timing-Jitter lag dagegen nur bei etwa 0.003–0.023. Wenn sehr schwaches oder extrem unruhig getastetes CW fehlt, kann der strenge Kanal mit `CW_MAX_MISFIT=0.06` oder `0.14` gelockert werden; umgekehrt kann `CW_AUTO_MAX_MISFIT=0.04` den Auto-Kanal ebenfalls beruhigen — dann zeigt er aber bei Störnebel wieder fast nichts mehr.
6. **Priors bei bekanntem Betrieb:** Für eine bekannte Frequenz/Geschwindigkeit kann zusätzlich experimentiert werden:

   ```bash
   CW_DUAL=off ./cw-live --carrier 700 --wpm 20
   CW_DUAL=off ./cw-live --freq 700
   ```

   `--freq` ist ein harter Lock, `--carrier` nur eine weiche Vorgabe. Ein WPM-Prior kann beim Einlocken helfen, ist aber kein Rauschfilter.
7. **Archive später erneut dekodieren:** Der Streaming-Decoder von morse-rs ist auf niedrige Latenz ausgelegt und nutzt das kleine neuronale Modell nicht. Die Batch-Dekodierung nutzt es dagegen und kann schwache oder verrauschte Abschnitte später oft besser beurteilen. Außerdem kann Batch `--channels all` mehrere gleichzeitig hörbare Stationen trennen. Beispiele:

   ```bash
   bin/morse decode recordings/cw-2026-12-22_08-35-14.flac
   bin/morse decode --freq 700 recordings/cw-2026-12-22_08-35-14.flac
   bin/morse decode --channels all recordings/cw-2026-12-22_08-35-14.flac
   ```

8. **NF-Bandpass nur als Experiment:** Ein zusätzlicher 550–850-Hz-Bandpass kann außerhalb liegende Störer reduzieren, hilft aber nicht gegen Störungen im Durchlassbereich und kann bei falscher Wahl echte Signale beschädigen. Das Roharchiv bleibt deshalb absichtlich ungefiltert.

`morse-rs` ist rausch- und schwankungstolerant, aber bei 0 dB SNR, sehr starken Impulsstörungen oder überlagernden Stationen sind Fehler normal. Die verlustfreie Originalaufnahme bleibt deshalb immer die Referenz für späteres erneutes Dekodieren oder Trainieren.

## Trainingsclips später schneiden

Beispiel für einen Ausschnitt aus einem Segment:

```bash
ffmpeg -ss 123.45 -t 12.0 -i recordings/cw-2026-12-22_08-35-14.flac clip.wav
```

`start_s`/`end_s` aus den Decoderereignissen sind relativ zur gesamten Capture-Session, nicht direkt zur einzelnen FLAC-Datei. Zuerst in `logs/cw-session-*.json` das Segment suchen, dessen `stream_start_s`/`stream_end_s` den gewünschten Zeitpunkt enthält; danach `start_s - stream_start_s` als `-ss`-Wert verwenden.

## Komponenten

- Python-Steuerung in `cw_decoder/`
- `pw-record` für PipeWire-Capture
- `ffmpeg` für FLAC
- `morse-rs` 0.2.0 als CW-Decoder, bevorzugt über die Python-Bindings in `vendor/morse_rs`; das CLI liegt zusätzlich in `bin/morse` und dient als Fallback bzw. für Batch-Neuanalysen
- `ft8_lib` (MIT, Kārlis Goba) als FT8-Decoder, vendored als Quelltext in `vendor/ft8_lib/`, lokal per gcc gebaut

Lizenz, Revision und Drittlizenzen von morse-rs liegen in `third_party/`. Die Python-Bindings können mit `scripts/build-morse-python.sh` reproduziert werden, das CLI mit `scripts/build-morse-rs.sh`.
