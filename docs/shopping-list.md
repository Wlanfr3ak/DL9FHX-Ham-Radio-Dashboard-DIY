# Shopping List — Ferrite Noise Suppression (EN)

For shop visit (Jaycar). German twin: `einkaufsliste.md`. Last updated: 2026-12-27.

## What I need them for

Common-mode chokes on the cable harness of an HF receiving station
(Yaesu FT-897 + PC + tuner + bench PSU) to suppress RFI / switching noise
on 40 m / 20 m amateur bands. All conductors of each cable go through the
core together.

## Ferrites per cable (Jaycar)

| Cable | Core | Jaycar No. | Qty | Mounting |
|---|---|---|---|---|
| **230V AC mains lead -> PSU (MP3090)** | U25 large | U25 | 1 | all conductors together, 2-3 turns, at the PSU case |
| **PSU -> FT-897 (DC)** | U25 large | U25 | 1 | both conductors, 2-3 turns, near PSU output |
| **PSU -> antenna tuner (DC)** | U25 large | U25 | 1 | both conductors, 2-3 turns, near PSU |
| **Notebook brick DC side** (if used again) | U25 large | U25 | 1 | both conductors at the brick case |
| **Anker car-adapter 12V input** (single-PSU plan) | U25 large | U25 | 1 | both conductors, right at the adapter |
| **USB-C (Anker -> notebook)** | U15 | LF1294 | 1 | thin cable -> 3-5 turns, near adapter |
| **USB-A (notebook -> USB audio interface)** | U15/U16 | LF1294/LF1292 | 1 | 3-4 loops, notebook side |
| **3.5mm AF cable (interface -> radio)** | U15/U16 | LF1294/LF1292 | 1-2 | 3-4 loops, interface side first |
| **Coax** | toroid L15 | LO1238 | 1-2 | 8-10 turns on thin coax, radio side FIRST |

## Compact pick list

| Item | Jaycar No. | Qty | ~Price |
|---|---|---|---|
| Clamp ferrite U25 (10-12 mm) | U25 | **5** | ~20-25 NZ$ each |
| Clamp ferrite U15 (up to 7 mm, 2-pack) | LF1294 | 1 pack | ~13-15 NZ$ |
| Clamp ferrite U16 (up to 8 mm, 4-pack) | LF1292 | 1 pack | ~17-22 NZ$ |
| Toroid L15 (35x21x13 mm, 2-pack) | LO1238 | 1 pack | 9.50 NZ$ |
| Small cable ties | — | 1 pack | ~5 NZ$ |

**Budget: ~120-140 NZ$** (U25 is the cost driver; if cutting back start with 3:
AC lead + FT-897 DC + Anker input)

## Key rules

- Turns multiply effectiveness: 3 loops ≈ 9x impedance. These cores are tuned
  for 25-500 MHz — on 7-14 MHz turns are mandatory.
- Always put **all conductors together** through the core (otherwise useless).
- Keep the existing ground bonding PSU/tuner/radio — bonded chassis prevent
  potential differences; ferrites fight common-mode ON cables, not grounding.
- EFHW special rule: coax choke radio side first, NOT at the feedpoint —
  the coax shield is the endfed's counterpoise.
- Don't forget the AC side: the PSU feeds noise back into the house wiring,
  which then radiates it towards the antenna.

## Already done

- [x] **Ugly balun** on the coax (air-core, 6-8 turns, ~15 cm) — built Dec 26.
      First midday measurement: impulses -75 %, noise floor -4 dB (indication,
      evening counter-check pending)

## Install & measurement order

One change at a time, each with before/after measurement — see
`ferrite-build-guide.md` (EN) / `bauanleitung-entstoerung.md` (DE).

## Later (at home, not holiday shopping)

- 2x 3.5mm stereo plugs + two-core cable: RTS->KEY adapter for PC CW keying
  (Digirig audio ring 2 = RTS switch -> FT-897 KEY jack; Y-cable, reversible)
- Eventually: PSU with protective-earth mains lead (long-term option)
