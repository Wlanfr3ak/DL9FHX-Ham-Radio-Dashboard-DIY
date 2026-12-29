# Einkaufsliste — Entstoerung & Zubehoer

Laufende Liste, wird bei Bedarf aktualisiert. Stand: 27.12.2026.
Englische Fassung: `shopping-list.md`. Bau-/Messanleitung:
`bauanleitung-entstoerung.md` (DE) / `ferrite-build-guide.md` (EN).

## Ferrite pro Kabel (Jaycar)

| Kabel | Kern | Jaycar-Nr. | Anzahl | Montage |
|---|---|---|---|---|
| **230-V-AC-Zuleitung zum MP3090** | U25 gross | U25 | 1 | alle Adern gemeinsam (Schutzleiter mit, falls 3-adrig), 2-3 Windungen, direkt am Netzteil |
| **MP3090 -> FT-897 (DC)** | U25 gross | U25 | 1 | beide Adern, 2-3 Windungen, nahe Netzteil (optional 2. nahe Geraet) |
| **MP3090 -> Tuner (DC)** | U25 gross | U25 | 1 | beide Adern, 2-3 Windungen, nahe Netzteil |
| **Notebook-Netzteil DC-Seite** (wenn wieder in Betrieb) | U25 gross | U25 | 1 | beide Adern am Netzteilgehaeuse |
| **Anker-Adapter 12-V-Eingang** (Ein-Netzteil-Plan) | U25 gross | U25 | 1 | beide Adern, direkt am Adapter — haelt sein Schaltrauschen aus der gemeinsamen 12-V-Schiene |
| **USB-C (Anker -> Notebook)** | U15 | LF1294 | 1 | duenn -> 3-5 Windungen moeglich, nahe Adapter |
| **USB-A (Notebook -> Digirig)** | U15/U16 | LF1294/LF1292 | 1 | 3-4 Schleifen, notebookseitig |
| **3,5-mm-AF (Digirig -> FT-897)** | U15/U16 | LF1294/LF1292 | 1-2 | 3-4 Schleifen, digirigseitig zuerst |
| **Koax** | Toroid L15 | LO1238 | 1-2 | 8-10 Windungen bei duennem Koax, fungeraetseitig ZUERST |

## Stueckliste kompakt

| Artikel | Jaycar-Nr. | Stueck | ~Preis |
|---|---|---|---|
| Klammerkern U25 (10-12 mm) | U25 | **5** | ~20-25 NZ$/Stk |
| Klammerkern U15 (bis 7 mm, 2er) | LF1294 | 1 Pack | ~13-15 NZ$ |
| Klammerkern U16 (bis 8 mm, 4er) | LF1292 | 1 Pack | ~17-22 NZ$ |
| Toroid L15 (35x21x13 mm, 2er) | LO1238 | 1 Pack | 9,50 NZ$ |
| Kabelbinder klein | — | 1 Pack | ~5 NZ$ |

**Budget: ~120-140 NZ$** (U25 ist der Posten; bei Bedarf zuerst 3 Stueck: AC + FT-897-DC + Anker-Eingang)

## Merksaetze

- Windungen potenzieren die Wirkung: 3 Schleifen ≈ 9-fache Impedanz. Die Kerne sind
  auf 25-500 MHz optimiert — auf 7-14 MHz sind Windungen Pflicht.
- Immer **beide Adern gemeinsam** durch den Kern (sonst wirkungslos).
- **Masseverbindung Netzteil/Tuner/Funkgeraet ist richtig und bleibt** — gebondete
  Gehaeuse verhindern Potentialunterschiede; Ferrite bekaempfen Gleichtakt AUF den
  Kabeln, nicht die Erdung.
- EFHW-Sonderregel: Koax-Choke fungeraetseitig zuerst, NICHT am Speisepunkt —
  die Koax-Abschirmung ist bei der Endfed das Gegengewicht.
- AC-Seite nicht vergessen: Das Netzteil speist Stoerung rueckwaerts ins Hausnetz,
  die Hausverkabelung strahlt sie zur Antenne ab.

## Erledigt / gebaut

- [x] **Ugly Balun** am Koax (Luftkern, 6-8 Windungen, ~15 cm) — gebaut 26.12.
      Erste Messung mittags: Impulse -75 %, Rauschboden -4 dB (Indiz, Abend-Gegenprobe offen)

## Einbau- und Messreihenfolge

Jede Massnahme einzeln mit Vorher/Nachher-Protokoll (Rauschboden, Wanderstoerer,
Impulsrate im Mitschnitt — niemals zwei Aenderungen gleichzeitig):

1. Notebook-Seite: Anker-Adapter nackt messen (gegen Akku-Baseline), dann U25 am 12-V-Eingang
2. MP3090 AC-Zuleitung (U25) — Messung
3. FT-897-DC + Tuner-DC (U25) — Messung
4. USB-A / USB-C (U15/U16) — Messung inkl. 1-kHz-Systemtoene
5. 3,5-mm-AF (U15/U16) — Messung
6. Koax (Toroid bzw. Balun-Wirkung quantifizieren) — Messung

## Spaeter (daheim, kein Urlaubsbedarf)

- 2x 3,5-mm-Stereo-Stecker + zweiadriges Kabel: RTS->KEY-Adapter fuer PC-CW-Keying
  (Digirig Audio Ring 2 = RTS-Schalter -> KEY-Buchse FT-897; Y-Kabel, reversibel)
- Bei Gelegenheit: Netzteil mit Schutzkontakt (langfristige Option gegen Gleichtakt)

## CW-TX-Ausbau (siehe `cw-tx-ausbau.md` fuer beide Wege)

- **Weg 1 (Audio-CW, empfohlen):** Mini-DIN-Stecker 6-pol (PS/2-Form) +
  geschirmtes 4-adriges Kabel → Digirig-Datenkabel selbst bauen
  (DATA-Port FT-897: Pin1 DATA IN ← SPK, Pin2 GND, Pin3 PTT ← GPIO3,
  Pin5 DATA OUT → MIC). Keine Zusatz-Hardware.
- **Weg 2 (RTS→KEY):** USB→Seriell-Adapter mit herausgefuehrtem RTS/DTR
  (FT232 o.ae.) + NPN-Transistor (2N2222/BC547) + Basiswiderstand 4,7 kΩ
  — oder Optokoppler 4N35 fuer galvanische Trennung — + 3,5-mm-Klinken-
  stecker an die KEY-Buchse des FT-897.
- CAT-Kabel (USB-seriell → ACC/CAT-Buchse) — QRG/Mode/S-Meter automatisch
  ins Eventlog (Hamlib).
