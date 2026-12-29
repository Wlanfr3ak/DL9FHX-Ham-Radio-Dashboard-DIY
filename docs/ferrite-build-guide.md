# Build Guide + Measurement Protocol — Ferrite Noise Suppression (EN)

Step-by-step checklist. Each step = one hardware change + one measurement.
**Golden rule: NEVER change two things at once** — otherwise nobody knows what worked.

## Preparation (once)

- [ ] Ferrites + cable ties ready (see `shopping-list.md`)
- [ ] cw-live running and recording (the recording IS the measurement source)
- [ ] Radio on 40 m or 20 m CW/USB, NB off, DNR/DNF off, AGC SLOW
- [ ] Pen & paper: note the **clock time** for EVERY step —
      timestamps in the recording define the measurement windows!
- [ ] Marker/labels: label each mounted ferrite (U25-1, U25-2, ...)
      so it stays clear which core sits where

## Measurement rules

- **At least 5 minutes** of unchanged setup per step
- Do not tune the radio during a measurement (same band, same QRG)
- Metrics per window (Devin evaluates): noise floor (median dBFS),
  wandering interferer, impulse rate; on USB steps also the 1-kHz system tones
- Before/after comparisons only valid with same band + time of day + setup

## Step 0 — Baseline

- [ ] 5–10 min recording of current state
- [ ] Note time: `Step 0, baseline, HH:MM`

## Step 1 — Anker adapter bare (single-PSU plan)

Notebook brick unplugged, notebook on Anker 12V->USB-C at the MP3090.

- [ ] Anker adapter on MP3090, notebook connected via USB-C
- [ ] 5–10 min recording — `Step 1, Anker bare, HH:MM`
- [ ] Check expectations: wandering tone (350-480 Hz) back? Noise floor vs. battery?

## Step 2 — U25 on the Anker 12V input

- [ ] U25-1: both conductors of the 12V input lead together, 2-3 turns,
      clamp right at the Anker adapter, cable tie
- [ ] 5 min recording — `Step 2, U25-1 Anker input, HH:MM`

## Step 3 — U25 on the 230V AC mains lead (MP3090)

- [ ] U25-2: both conductors (live+neutral; include earth conductor in the bundle
      if a 3-core lead fits), 2-3 turns, right at the PSU case
- [ ] 5 min recording — `Step 3, U25-2 AC lead, HH:MM`

## Step 4 — U25 on the DC lead PSU -> FT-897

- [ ] U25-3: both conductors, 2-3 turns, near the PSU output
- [ ] 5 min recording — `Step 4, U25-3 DC-FT897, HH:MM`

## Step 5 — U25 on the DC lead PSU -> tuner

- [ ] U25-4: both conductors, 2-3 turns, near the PSU
- [ ] 5 min recording — `Step 5, U25-4 DC-tuner, HH:MM`

## Step 6 — U15 on the USB-C cable (Anker -> notebook)

- [ ] U15-1: 3-5 turns possible (thin cable), near the Anker adapter
- [ ] 5 min recording — `Step 6, U15-1 USB-C, HH:MM`
- [ ] Additional metric: 1000/2000/375/240 Hz system tones

## Step 7 — U15 on the USB-A cable (notebook -> Digirig)

- [ ] U15-2: 3-4 loops, notebook side
- [ ] 5 min recording — `Step 7, U15-2 USB-A, HH:MM`
- [ ] Additional metric: system tones (should drop here if USB is the source)

## Step 8 — U15 on the 3.5mm AF cable (Digirig -> FT-897)

- [ ] U15-3: 3-4 loops, Digirig side (optional second clamp at radio side)
- [ ] 5 min recording — `Step 8, U15-3 AF cable, HH:MM`

## Step 9 — Toroid on the coax (in addition to the ugly balun)

- [ ] Toroid L15: 8-10 turns on thin coax, **radio side first** —
      NOT at the feedpoint (coax shield = EFHW counterpoise!)
- [ ] 5–10 min recording — `Step 9, toroid coax, HH:MM`
- [ ] Also compare against "no balun no toroid" recording (Dec 23)

## Wrap-up

- [ ] Overall comparison baseline -> final state (noise floor, impulses, wanderer, system tones)
- [ ] Have results written into AGENTS.md (Betriebswissen)
- [ ] Photo of mounted ferrites (do NOT commit — may leak location hints)

## Notes template

```
Step  | Measure                | Time HH:MM | Remark
0     | baseline               |            |
1     | Anker bare             |            |
2     | U25-1 Anker input      |            |
3     | U25-2 AC PSU           |            |
4     | U25-3 DC-FT897         |            |
5     | U25-4 DC-tuner         |            |
6     | U15-1 USB-C            |            |
7     | U15-2 USB-A            |            |
8     | U15-3 AF cable         |            |
9     | toroid coax            |            |
```
