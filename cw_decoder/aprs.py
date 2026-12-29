"""APRS-RX: 1200-Baud-AFSK (Bell 202) -> AX.25-UI-Frames -> APRS-Nutzdaten.

Reine stdlib+numpy-Implementierung (keine externen Tools). Gedacht fuer den
ZL-APRS-Kanal 144.640 MHz FM-N; der Demodulator laeuft als Stream aus dem
Ringpuffer mit und findet Frames ohne Frequenzwissen.

Pipeline: FM-Diskriminator (Verzoegerungs-Produkt) -> Tiefpass -> Bit-Slicer
mit digitaler PLL -> NRZI -> HDLC-Frames (0x7E, De-Stuffing, FCS X.25) ->
AX.25-Adressen -> APRS-Payload (Position unkomprimiert, Status, Message,
Telemetrie-Rohform).

Selbsttest: python3 -m cw_decoder.aprs   (synthetisiert + dekodiert Frames)
"""

from __future__ import annotations

import math

import numpy as np

RATE = 48000
BAUD = 1200
SPS = RATE / BAUD  # 40 samples/symbol
DELAY_K = 24       # diskriminator-verzoegerung: 1200/2200 Hz -> gegenphasig


# ---------------------------------------------------------------- demod ----

class AFSKDemod:
    """AFSK-Bitstrom aus int16-PCM (48 kHz mono). Liefert (bit,)-Liste."""

    def __init__(self) -> None:
        self._x_hist = np.zeros(DELAY_K, dtype=np.float64)
        self._lp = 0.0               # iir-tiefpass-zustand
        self._clock = 0.0            # pll-phase 0..1
        self._prev_sign = 0
        self._prev_level = 0         # nrzi-pegel des letzten bits

    def feed(self, pcm: np.ndarray) -> list[int]:
        x = pcm.astype(np.float64) / 32768.0
        buf = np.concatenate([self._x_hist, x])
        self._x_hist = x[-DELAY_K:].copy()
        disc = buf[DELAY_K:] * buf[:-DELAY_K]      # verzoegerungs-produkt
        # iir-tiefpass (einpolig, ~600 Hz) glaettet 2f-anteile
        a = 0.16
        n = len(disc)
        out = np.empty(n)
        lp = self._lp
        for i in range(n):
            lp += a * (disc[i] - lp)
            out[i] = lp
        self._lp = lp
        # bit-slicer: digitale pll — bei nulldurchgang phase zuruecksetzen,
        # bit jeweils bei phase ~0.5 (symbolmitte) abtasten
        bits: list[int] = []
        phase = self._clock
        prev = self._prev_sign
        prev_level = self._prev_level
        for i in range(n):
            phase += 1.0 / SPS
            s = 1 if out[i] > 0 else (-1 if out[i] < 0 else prev)
            if s != prev and phase > 0.25:          # transition -> pll-snap
                phase = 0.0
            if phase >= 0.5:
                level = 1 if s > 0 else 0            # nrzi-pegel (tonlage)
                # nrzi -> datenbit: wechsel=0, gleicher pegel=1
                bits.append(0 if level != prev_level else 1)
                prev_level = level
                phase -= 1.0
            prev = s
        self._clock = phase
        self._prev_sign = prev
        self._prev_level = prev_level
        return bits


# ------------------------------------------------------------- ax.25 ----

def _destuff(bits: list[int]) -> list[int]:
    out, ones = [], 0
    for b in bits:
        if ones == 5 and b == 0:
            ones = 0
            continue
        out.append(b)
        ones = ones + 1 if b else 0
    return out


def _bytes(bits: list[int]) -> bytes:
    val = []
    for i in range(0, len(bits) - 7, 8):
        val.append(sum(bits[i + j] << j for j in range(8)))
    return bytes(val)


def _fcs(data: bytes) -> int:
    crc = 0xFFFF
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc ^ 0xFFFF


def _addr(b: bytes) -> tuple[str, int]:
    call = "".join(chr(c >> 1) for c in b[:6]).strip()
    return call, (b[6] >> 1) & 0xF


class HDLC:
    """Sammelt HDLC-Frames (0x7E ... FCS) aus dem Bitstrom."""

    FLAG = 0x7E

    def __init__(self) -> None:
        self._cur: list[int] = []
        self._in_frame = False
        self._prev8 = 0

    def feed(self, bits: list[int]) -> list[bytes]:
        frames = []
        for b in bits:
            self._prev8 = ((self._prev8 << 1) | b) & 0xFF
            if self._prev8 == self.FLAG:
                if self._in_frame and len(self._cur) >= 8:
                    raw = _bytes(_destuff(self._cur))
                    if len(raw) > 2 and _fcs(raw[:-2]) == int.from_bytes(raw[-2:], "little"):
                        frames.append(raw[:-2])
                self._cur = []
                self._in_frame = True
            elif self._prev8 == 0x7F:                    # abort
                self._cur = []
                self._in_frame = False
            elif self._in_frame:
                self._cur.append(b)
                if len(self._cur) > 2600:              # mux-guard
                    self._cur = []
                    self._in_frame = False
        return frames


def parse_ax25(frame: bytes) -> dict | None:
    if len(frame) < 17:
        return None
    dst, _ = _addr(frame[0:7])
    src, ssid = _addr(frame[7:14])
    path = []
    off = 14
    while not (frame[off - 1] & 1):                    # letztes addr-byte hat bit0=1
        if off + 7 > len(frame):
            return None
        via, vssid = _addr(frame[off:off + 7])
        path.append(via + (f"-{vssid}" if vssid else ""))
        off += 7
    if off + 2 > len(frame):
        return None
    ctrl, pid = frame[off], frame[off + 1]
    if ctrl & 3 != 3:                                  # nur UI-frames
        return None
    info = frame[off + 2:]
    return {
        "dst": dst, "src": src + (f"-{ssid}" if ssid else ""),
        "via": path, "pid": pid, "info": info,
    }


# --------------------------------------------------------------- aprs ----

def _pos_deg(txt: str) -> float | None:
    try:
        if "S" in txt or "N" in txt:
            d = int(txt[:2]); m = float(txt[2:7])
            return (d + m / 60) * (-1 if txt[7] == "S" else 1)
        d = int(txt[:3]); m = float(txt[3:8])
        return (d + m / 60) * (-1 if txt[8] == "W" else 1)
    except (ValueError, IndexError):
        return None
    return None


def parse_aprs(pkt: dict) -> dict:
    info = pkt["info"]
    try:
        s = info.decode("latin-1")
    except Exception:
        s = repr(info)
    out = {
        "src": pkt["src"], "dst": pkt["dst"], "via": pkt["via"],
        "type": "raw", "text": s,
    }
    if not s:
        out["type"] = "leer"
        return out
    kind = s[0]
    body = s[1:]
    if kind in ("!", "=", "/", "@") and len(body) >= 18:
        # !DDMM.mmN/DDDMM.mmW$  bzw. /HHMMSSxDDMM.mmN...
        off = 7 if kind in ("/", "@") else 0
        lat = _pos_deg(body[off:off + 8])
        lon = _pos_deg(body[off + 9:off + 18]) if len(body) >= off + 18 else None
        if lat is not None and lon is not None:
            out.update(type="position", lat=round(lat, 5), lon=round(lon, 5),
                       symbol=body[off + 8] + body[off + 18] if len(body) > off + 18 else body[off + 8],
                       comment=body[off + 19:].strip())
        else:
            out["type"] = "position-unkomprimiert?"
    elif kind == ">":
        out["type"] = "status"
    elif kind == ":":
        out["type"] = "message"
    elif kind == ";":
        out["type"] = "object"
    elif kind == "'":
        out["type"] = "mice"
    elif kind == "`":
        out["type"] = "mice-old"
    elif kind == "T":
        out["type"] = "telemetry"
    elif kind == "{":
        out["type"] = "user-defined"
    else:
        out["type"] = f"other:{kind}"
    return out


class APRSDecoder:
    """End-to-end: PCM rein, APRS-Events raus."""

    def __init__(self) -> None:
        self.demod = AFSKDemod()
        self.hdlc = HDLC()
        self._bitbuf: list[int] = []

    def feed(self, pcm: np.ndarray) -> list[dict]:
        events = []
        bits = self.demod.feed(pcm)
        if not bits:
            return events
        self._bitbuf.extend(bits)
        frames = self.hdlc.feed(bits)
        for fr in frames:
            pkt = parse_ax25(fr)
            if pkt is None:
                continue
            events.append(parse_aprs(pkt))
        if len(self._bitbuf) > 4000:
            del self._bitbuf[:-2000]
        return events


# ------------------------------------------------------------ selftest ----

def _nrzi_encode(bits: list[int]) -> list[int]:
    out, lvl = [], 0
    for b in bits:
        if not b:
            lvl ^= 1
        out.append(lvl)
    return out


def _stuff(bits: list[int]) -> list[int]:
    out, ones = [], 0
    for b in bits:
        out.append(b)
        ones = ones + 1 if b else 0
        if ones == 5:
            out.append(0)
            ones = 0
    return out


def _ax25_frame(src: str, dst: str, via: list[str], info: bytes) -> bytes:
    def enc(call: str, last: bool) -> bytes:
        c, _, s = call.partition("-")
        c = c.ljust(6)[:6]
        ssid = int(s) if s else 0
        return bytes([(ord(ch) << 1) for ch in c]) + bytes([((ssid & 0xF) << 1) | 0x60 | (1 if last else 0)])

    addrs = enc(dst, False) + enc(src, not via)
    for i, v in enumerate(via):
        addrs += enc(v, i == len(via) - 1)
    fcs_in = addrs + bytes([0x03, 0xF0]) + info
    f = _fcs(fcs_in)
    return fcs_in + f.to_bytes(2, "little")


def synth_afsk(info: bytes, src: str = "ZL2TST-9", dst: str = "APRS",
               via: list[str] | None = None, rate: int = RATE,
               snr_db: float = 20.0) -> np.ndarray:
    """Erzeugt ein AFSK-moduliertes Testsignal (Selbsttest/Verifikation)."""
    frame = _ax25_frame(src, dst, via or [], info)
    bits: list[int] = []
    for _ in range(30):
        bits += [0, 1, 1, 1, 1, 1, 1, 0]
    payload = [b for byte in frame for b in [(byte >> j) & 1 for j in range(8)]]
    bits += _stuff(payload)
    for _ in range(4):
        bits += [0, 1, 1, 1, 1, 1, 1, 0]
    nrz = _nrzi_encode(bits)
    n = int(len(nrz) * (rate / BAUD)) + rate // 10
    t = np.arange(n) / rate
    sym = np.repeat(nrz, int(rate / BAUD))[:n]
    if len(sym) < n:
        sym = np.pad(sym, (0, n - len(sym)), constant_values=1)
    freq = np.where(sym == 1, 2200.0, 1200.0)
    phase = np.cumsum(2 * np.pi * freq / rate)
    sig = 0.6 * np.sin(phase)
    noise = np.sqrt(10 ** (-snr_db / 10) * np.mean(sig ** 2))
    sig += noise * np.random.default_rng(1).standard_normal(n)
    return np.clip(sig * 32767, -32768, 32767).astype(np.int16)


def selftest() -> int:
    dec = APRSDecoder()
    msgs = [
        b"!3955.64S/17502.98E>APRS-Test Whanganui",
        b":ZL1ABCD  :hello 73",
        b">RX-only iGate online",
        b"@250000z3955.64S/17502.98E>beacon",
    ]
    found: list[dict] = []
    for info in msgs:
        pcm = synth_afsk(info, snr_db=15.0)
        for i in range(0, len(pcm), 4800):
            found += dec.feed(pcm[i:i + 4800])
    ok = len(found) >= 3
    for e in found:
        print(" ", e["src"], "->", e["dst"], "|", e["type"], "|",
              (e.get("lat"), e.get("lon")) if e["type"] == "position" else e["text"][:48])
    print(f"selftest: {len(found)}/4 frames dekodiert -> {'OK' if ok else 'FEHLER'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(selftest())
