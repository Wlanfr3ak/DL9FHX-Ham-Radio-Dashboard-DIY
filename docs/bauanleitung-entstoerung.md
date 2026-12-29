# Bauanleitung + Messprotokoll — Ferrit-Entstoerung

Schritt-fuer-Schritt-Checkliste. Jeder Schritt = eine Baumassnahme + eine Messung.
**Goldene Regel: NIE zwei Aenderungen gleichzeitig** — sonst weiss niemand, was wirkte.

## Vorbereitung (einmalig)

- [ ] Ferrite + Kabelbinder bereit (siehe `einkaufsliste.md`)
- [ ] cw-live laeuft und nimmt auf (Mitschnitt = Messwertquelle)
- [ ] Funkgeraet auf 40 m oder 20 m CW/USB, NB aus, DNR/DNF aus, AGC SLOW
- [ ] Zettel/Notiz bereit: zu JEDEM Schritt die **Uhrzeit** notieren —
      die Zeitstempel im Mitschnitt sind die Messfenster!
- [ ] Edding/Etiketten: jeden montierten Ferrit beschriften (U25-1, U25-2, ...)
      damit spaeter klar ist, welcher Kern wo sitzt

## Messregeln

- Je Schritt **mindestens 5 Minuten** Aufnahme mit unveraendertem Setup
- Waehrend der Messung nicht am Funkgeraet abstimmen (gleiches Band, gleiche QRG)
- Messgroessen pro Fenster (Devin wertet aus): Rauschboden (median dBFS),
  Wanderstoerer, Impulsrate, bei USB-Schritten zusaetzlich 1-kHz-Systemtoene
- Vorher/Nachher nur vergleichen, wenn Band + Tageszeit + Setup sonst gleich

## Schritt 0 — Basislinie

- [ ] 5–10 min Aufnahme im IST-Zustand (so wie aktuell betrieben)
- [ ] Uhrzeit notieren: `Schritt 0, Basis, HH:MM`

## Schritt 1 — Anker-Adapter nackt (Ein-Netzteil-Plan)

Notebook-Netzteil ab, Notebook an Anker 12V->USB-C am MP3090.

- [ ] Anker-Adapter an MP3090, Notebook per USB-C anschliessen
- [ ] 5–10 min Aufnahme — `Schritt 1, Anker nackt, HH:MM`
- [ ] Erwartung pruefen: Wanderstoerer (350-480 Hz) zurueck? Rauschboden vs. Akku?

## Schritt 2 — U25 am Anker-12-V-Eingang

- [ ] U25-1: beide Adern des 12-V-Eingangskabels gemeinsam, 2-3 Windungen,
      Klammer direkt am Anker-Adapter, Kabelbinder
- [ ] 5 min Aufnahme — `Schritt 2, U25-1 Anker-Eingang, HH:MM`

## Schritt 3 — U25 an der 230-V-AC-Zuleitung (MP3090)

- [ ] U25-2: beide Adern (Phase+Neutralleiter, Schutzleiter MIT durch den Kern,
      sofern 3-adrig als Buendel moeglich), 2-3 Windungen, direkt am Netzteilgehaeuse
- [ ] 5 min Aufnahme — `Schritt 3, U25-2 AC-Zuleitung, HH:MM`

## Schritt 4 — U25 am DC-Kabel Netzteil -> FT-897

- [ ] U25-3: beide Adern, 2-3 Windungen, nahe Netzteil-Ausgang
- [ ] 5 min Aufnahme — `Schritt 4, U25-3 DC-FT897, HH:MM`

## Schritt 5 — U25 am DC-Kabel Netzteil -> Tuner

- [ ] U25-4: beide Adern, 2-3 Windungen, nahe Netzteil
- [ ] 5 min Aufnahme — `Schritt 5, U25-4 DC-Tuner, HH:MM`

## Schritt 6 — U15 am USB-C-Kabel (Anker -> Notebook)

- [ ] U15-1: 3-5 Windungen moeglich (Kabel duenn), nahe Anker-Adapter
- [ ] 5 min Aufnahme — `Schritt 6, U15-1 USB-C, HH:MM`
- [ ] Messung zusaetzlich: 1000/2000/375/240-Hz-Systemtoene

## Schritt 7 — U15 am USB-A-Kabel (Notebook -> Digirig)

- [ ] U15-2: 3-4 Schleifen, notebookseitig
- [ ] 5 min Aufnahme — `Schritt 7, U15-2 USB-A, HH:MM`
- [ ] Messung zusaetzlich: Systemtoene (sollten hier fallen, falls USB die Quelle)

## Schritt 8 — U15 am 3,5-mm-AF-Kabel (Digirig -> FT-897)

- [ ] U15-3: 3-4 Schleifen, digirigseitig (bei Bedarf zweite Klammer fungeraetseitig)
- [ ] 5 min Aufnahme — `Schritt 8, U15-3 AF-Kabel, HH:MM`

## Schritt 9 — Toroid am Koax (Ergaenzung zum Ugly Balun)

- [ ] Toroid L15: 8-10 Windungen bei duennem Koax, **fungeraetseitig** —
      NICHT am Speisepunkt (Koax-Abschirmung = EFHW-Gegengewicht!)
- [ ] 5-10 min Aufnahme — `Schritt 9, Toroid Koax, HH:MM`
- [ ] Vergleich auch gegen Aufnahme „ohne Balun ohne Toroid" (23.12.)

## Abschluss

- [ ] Gesamtvergleich Basis -> Endzustand (Rauschboden, Impulse, Wanderer, Systemtoene)
- [ ] Ergebnisse ins Betriebswissen (AGENTS.md) eintragen lassen
- [ ] Foto der montierten Ferrite (nicht committen — enthaelt Standort-Hinweise ggf.)

## Notizblock (Vorlage)

```
Schritt | Massnahme              | Zeit HH:MM | Bemerkung
0       | Basis                  |            |
1       | Anker nackt            |            |
2       | U25-1 Anker-Eingang    |            |
3       | U25-2 AC-Netzteil      |            |
4       | U25-3 DC-FT897         |            |
5       | U25-4 DC-Tuner         |            |
6       | U15-1 USB-C            |            |
7       | U15-2 USB-A            |            |
8       | U15-3 AF-Kabel         |            |
9       | Toroid Koax            |            |
```
