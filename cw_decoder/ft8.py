"""FT8-Slot-Dekodierung aus dem Live-Audiostream.

Zapft den Ringpuffer der Pipeline an, schneidet wanduhrgenaue 15-s-Slots
(FT8-Slots starten bei :00/:15/:30/:45), resampelt auf 12 kHz und dekodiert
ueber das vendored ft8_lib-Binary `decode_ft8`. Ergebnisse werden als
"ft8"-Events an die GUI gegeben und zusaetzlich in ein lesbares Log geschrieben.

Voraussetzung: Die Systemuhr muss NTP-synchron sein (FT8-Slot-Zeiten sind
absolut). Beim Start wird das geprueft und ggf. eine Warnung emittiert.
"""

import json
import re
import subprocess
import tempfile
import threading
import time
import wave
from datetime import datetime
from pathlib import Path

import numpy as np

from .geo import describe_stations

SLOT_SECONDS = 15
FT8_RATE = 12000
# zeilen des decode_ft8-demo: HHMMSS snr dt freq ~ text
LINE_RE = re.compile(r"^(\d{6})\s+([+-][\d.]+)\s+([+-][\d.]+)\s+(\d+)\s+~\s+(.+?)\s*$")


def resample_fft(samples: np.ndarray, src_rate: int, dst_rate: int) -> np.ndarray:
    """Ganzzahlige Dezimierung per FFT-Kuerzung mit sanftem Bandrand (wie Bandscan)."""
    factor = src_rate // dst_rate
    if factor <= 1 or len(samples) < factor * 2:
        return samples.astype(np.int16, copy=False)
    n = len(samples)
    nout = n // factor
    keep = nout // 2 + 1
    spectrum = np.fft.rfft(samples.astype(np.float32), n=n)
    taper = np.ones(keep, dtype=np.float32)
    edge = max(1, keep // 10)
    taper[keep - edge:] = np.cos(np.linspace(0, np.pi / 2, edge)) ** 2
    out = np.fft.irfft(spectrum[:keep] * taper, n=2 * (keep - 1)) / factor
    return np.clip(np.round(out), -32768, 32767).astype(np.int16)


def write_wav(path: str, samples: np.ndarray, rate: int) -> None:
    with wave.open(path, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(samples.astype("<i2").tobytes())


def ntp_synchronized() -> bool | None:
    """True/False wenn timedatectl antwortet, sonst None (unbekannt)."""
    try:
        proc = subprocess.run(
            ["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
            capture_output=True, text=True, timeout=4,
        )
        if proc.returncode == 0:
            return proc.stdout.strip().lower() == "yes"
    except Exception:
        pass
    return None


class FT8Worker:
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.config = pipeline.config
        self.binary = self._ensure_binary()
        self.thread: threading.Thread | None = None
        self.last_slot_end = 0
        self.slots_total = 0
        self.decoded_total = 0
        self.log_file = None
        self.log_path: Path | None = None

    def _ensure_binary(self) -> Path:
        binary = self.pipeline.root / "vendor" / "ft8_lib" / "decode_ft8"
        if not binary.exists():
            # einmalig versuchen, aus dem vendored quelltext zu bauen (gcc noetig)
            subprocess.run(
                ["make", "decode_ft8"], cwd=binary.parent,
                capture_output=True, text=True, timeout=240,
            )
        if not binary.exists():
            raise RuntimeError("decode_ft8 nicht baubar (gcc/make vorhanden?)")
        return binary

    def start(self) -> None:
        sync = ntp_synchronized()
        if sync is False:
            self.pipeline.emit(
                "warning",
                message="Systemuhr nicht NTP-synchron — FT8-Slotzeiten koennen verrutschen",
            )
        self.log_path = self.config.decoded_dir / f"ft8-log-{self.pipeline.stamp}.txt"
        self.log_file = self.log_path.open("w", encoding="utf-8", buffering=1)
        self.thread = threading.Thread(target=self._run, name="ft8-slots", daemon=True)
        self.thread.start()

    def _run(self) -> None:
        rate = self.config.rate
        while not self.pipeline.stop_event.wait(0.2):
            now = time.time()
            slot_end = int(now // SLOT_SECONDS) * SLOT_SECONDS
            if slot_end <= self.last_slot_end or now < slot_end + 0.6:
                continue
            self.last_slot_end = slot_end
            lag = self.pipeline.ring_epoch_reanchor(now)
            if lag is not None:
                self.pipeline.emit(
                    "warning",
                    message=f"Capture-Luecke {lag:.0f} s erkannt (Suspend?) — FT8-Slot-Anker neu gesetzt",
                )
            epoch0 = self.pipeline.capture_epoch0
            if epoch0 is None:
                continue
            start_idx = int((slot_end - SLOT_SECONDS - epoch0) * rate)
            need = SLOT_SECONDS * rate
            samples = self.pipeline.ring_slice(start_idx, need)
            if samples is None or len(samples) < int(need * 0.9):
                continue  # slot liegt (noch) nicht vollstaendig im ring
            try:
                messages, decode_ms = self._decode_slot(samples)
            except Exception as exc:
                self.pipeline.emit("warning", message=f"FT8-Dekodierung fehlgeschlagen: {exc}")
                continue
            self.slots_total += 1
            self.decoded_total += len(messages)
            slot_wall = datetime.fromtimestamp(slot_end - SLOT_SECONDS).astimezone()
            event = {
                "kind": "ft8",
                "slot_start": slot_wall.isoformat(timespec="seconds"),
                "messages": messages,
                "decode_ms": round(decode_ms, 1),
                "slots_total": self.slots_total,
                "decoded_total": self.decoded_total,
            }
            self._log_slot(slot_wall, messages)
            try:
                if self.pipeline.events_file is not None:
                    record = dict(event)
                    record["wall_time"] = datetime.now().astimezone().isoformat(timespec="milliseconds")
                    self.pipeline.events_file.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
            except OSError:
                pass
            self.pipeline.emit("ft8", event=event)

    def _decode_slot(self, samples: np.ndarray) -> tuple[list[dict], float]:
        pcm12k = resample_fft(samples, self.config.rate, FT8_RATE)
        tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False)
        tmp.close()
        path = tmp.name
        try:
            write_wav(path, pcm12k, FT8_RATE)
            t0 = time.perf_counter()
            proc = subprocess.run(
                [str(self.binary), path],
                capture_output=True, text=True, timeout=30,
            )
            decode_ms = (time.perf_counter() - t0) * 1000.0
        finally:
            Path(path).unlink(missing_ok=True)
        if proc.returncode != 0:
            raise RuntimeError(f"decode_ft8 rc={proc.returncode}")
        messages = []
        for line in proc.stdout.splitlines():
            match = LINE_RE.match(line)
            if not match:
                continue
            text = match.group(5)
            if "while unpacking" in text:
                continue  # crc-fehlerfaelle des decoders nicht anzeigen
            messages.append({
                "snr_db": float(match.group(2)),
                "dt_s": float(match.group(3)),
                "freq_hz": int(match.group(4)),
                "text": text,
                "stations": describe_stations(
                    text, self.config.qth_lat, self.config.qth_lon,
                ),
            })
        # staerkste zuerst, doppelte rufzeichen im selben slot nur einmal
        messages.sort(key=lambda m: -m["snr_db"])
        return messages, decode_ms

    def _log_slot(self, slot_wall: datetime, messages: list[dict]) -> None:
        if self.log_file is None:
            return
        for msg in messages:
            geo = "  ".join(
                f"{st['flag']}{st['entity']}" + (f" {st['dist_km']} km" if st["dist_km"] is not None else "")
                for st in msg.get("stations", [])
            )
            suffix = f"   [{geo}]" if geo else ""
            self.log_file.write(
                f"{slot_wall.strftime('%H:%M:%S')}  {msg['snr_db']:+5.1f} dB  "
                f"dt {msg['dt_s']:+.2f}  {msg['freq_hz']:4d} Hz  {msg['text']}{suffix}\n"
            )

    def close(self) -> None:
        try:
            if self.log_file is not None:
                self.log_file.close()
        except OSError:
            pass
