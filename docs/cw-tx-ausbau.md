# CW-TX-Ausbau — zwei Wege vom PC ans Funkgerät

Stand: 29.12.2026. Ziel: vom PC aus CW senden (manuell generiert oder per
Software), beweisbar ueber RBN-Skimmer. Aktuell haengt der Digirig nur am
Kopfhoererausgang → reine Empfangskette, kein TX moeglich.

Vorraussetzung fuer beide Wege: das Funkgeraet muss ein Signal vom PC
entgegennehmen koennen — entweder ueber den DATA-Port (Weg 1) oder ueber
die KEY-Buchse (Weg 2).

---

## Weg 1: Audio-CW ueber Digirig-Datenkabel (empfohlen, kein Zusatzloeten)

### Prinzip

Ein getasteter Sinuston im USB-Mode erzeugt auf der Luft **echtes CW**:
SSB sendet nur die Seitenband-Energie, ein 700-Hz-Ton entspricht exakt
der HF einer CW-Taste. Der Empfaenger (und RBN-Skimmer) hoert ganz
normales CW. Timing ist sample-genau — kein GPIO-Jitter.

Dasselbe Prinzip nutzt FLdigi fuer CW-TX.

### Hardware: Digirig-Datenkabel selbst bauen

Der FT-897 hat hinten den **DATA-Port (6-pol Mini-DIN)**:

| Pin | Signal | Richtung | Verbindung |
|-----|--------|----------|------------|
| 1 | DATA IN | → Geraet | TX-Audio vom Digirig SPK (Tip) |
| 2 | GND | — | gemeinsame Masse (Sleeve) |
| 3 | PTT | → Geraet | auf GND = TX; Digirig GPIO3 (offener Kollektor) |
| 4 | (frei) | — | — |
| 5 | DATA OUT | ← Geraet | RX-Audio, fester Pegel → Digirig MIC (Tip) |
| 6 | SQL | ← Geraet | Squelch-Status (optional, ungenutzt) |

**Einkaufsliste:**
- 1× Mini-DIN-Stecker, 6-pol (manche nennen ihn PS/2-Stecker-Form — Gehaeuse beachten)
- geschirmtes 4-adriges Kabel (zwei Stereo-Pfade) oder 2× 3,5-mm-Klinkenkabel
- je nach Digirig-Revision: 3,5-mm-Klinkenstecker oder Loetpads direkt am Digirig nutzen
- optional: Ferritklammer aufs fertige Kabel

### Software-Kette

```
Text/CW-Tool  →  getasteter 700-Hz-Ton (Audio)  →  Digirig SPK-Out → Pin 1 DATA IN
PTT vor/waehrend/hinter der Folge               →  GPIO3           → Pin 3 PTT
```

- **PTT:** `./bin/digirig-ptt on|off` (schon gebaut; steuert CM108-GPIO3
  per HID-Report, gleiche Methode wie direwolf/hamlib). Braucht
  Zugriffsrecht auf /dev/hidrawN → udev-Regel oder Gruppe.
- **Ton-Erzeugung:** FLdigi (CW-TX via Soundkarte), `ebook2cw` → WAV →
  `aplay -D <digirig-out>`, oder eigenes kleines Python-Skript
  (Dit/Dah-Tabelle → Sinusbursts → PCM).
- **Mode am Geraet:** USB (Audio-CW) — der Traeger der Seitenband-
  energie liegt auf `QRG + Ton-Frequenz`; die abgehoerte Anzeige
  entspricht der CW-Frequenz.

### Grenzen

- CW-Seitenband-Ton ist kein „echtes" Hardware-Keying — bei starkem
  ALC-/Compressor-Eingriff kann die Huelle verformen; TX-IF-Audiolevel
  konservativ einstellen
- USB-Mode zeigt eine andere angezeigte QRG als der CW-Mode — bei
  RBN-Abgleich daran denken (Audio-Frequenz einrechnen)

---

## Weg 2: echte KEY-Leitung — RTS→KEY-Adapter (der Lötweg)

### Prinzip

Der FT-897 hat die **3,5-mm-KEY-Buchse** (rueckseitig): Tip gegen Sleeve
kurzschliessen = Taste gedrueckt, Geraet sendet CW-Träger im CW-Mode.
Ein Transistor zwischen serieller RTS-Leitung und der KEY-Buchse macht
den PC zum elektronischen Schluessel. `cwdaemon` kann RTS/DTR direkt
tasten — derselbe Weg, den Hamlib und klassische Interfaces nehmen.

### Hardware: RTS→KEY-Adapter

```
USB-Seriell-Dongle (RTS/DTR)
        │
     [ Widerstand ~4,7k ]          3,5-mm-Klinkenstecker
        │                          Tip ── KEY (Taste)
     Basis/Transistor              Sleeve ─ GND
        │                              │
     Kollektor ────→ KEY (Tip)         │
     Emitter  ────→ GND (Sleeve)       │
        │
     (alternativ Optokoppler 4N35 fuer galvanische Trennung)
```

**Einkaufsliste:**
- USB→Seriell-Adapter mit herausgefuehrtem RTS/DTR (FT232 o.ae.) —
  oder ein fertiger „Interface-Adapter" der diese Pins nutzt
- NPN-Transistor (2N2222, BC547 o.ae.) + Basiswiderstand ~4,7 kΩ
  — oder Optokoppler 4N35 fuer saubere galvanische Trennung
- 3,5-mm-Klinkenstecker (Stereo, Tip=KEY)
- kleines Gehaeuse/Lochraster

**Wichtig:** der Digirig selbst hat **keine serielle Schnittstelle** —
er ist reine CM108-USB-Audio. Der RTS-Adapter braucht also einen
**eigenen USB-Seriell-Dongle** neben dem Digirig.

### Software-Kette

- `cwdaemon` (Text→Tastzeichen, steuert RTS/DTR)
- FLdigi (CW-TX via serielle KEY-Leitung)
- Hamlib-Keying wo vorhanden

### Grenzen

- Timing-Jitter der seriellen Leitung (~1–5 ms) — bei >30 WPM hoerbar;
  fuer klassische Geschwindigkeiten unkritisch
- Zusaetzlicher USB-Dongle und extra Buchse am Geraet noetig

---

## Vergleich / Entscheidung

| | Weg 1: Audio-CW | Weg 2: RTS→KEY |
|---|---|---|
| Extra-Hardware | nur Mini-DIN-Kabel | Seriell-Adapter + Transistor + Klinke |
| Loeten | 4 Pins | Adapter + Klinke |
| Timing | sample-genau | RTS-Jitter |
| Kompatibilitaet | FLdigi, Skripte | cwdaemon, FLdigi, klassische Tools |
| RBN-Beweis | ✅ | ✅ |

**Empfehlung:** Weg 1 zuerst — er ist minimalinvasiv, reicht fuer den
RBN-/Skimmer-Beweis und fuer eigene CQ-Rufe aus. Weg 2 als Ergaenzung,
falls echte Hardware-Keying-Wege (Paddle, externe Keyer, cwdaemon-
Oekosystem) dazukommen sollen.

## Noch offen

- Digirig-Datenkabel bauen/kaufen (Weg 1)
- USB-Seriell-Adapter + Transistor besorgen (Weg 2)
- `/dev/hidraw`-Rechte dauerhaft per udev-Regel (siehe .env-Session)
- Erster TX-Beweis: kurzes Audio-CW-CQ auf freier QRG, RBN-Abgleich
