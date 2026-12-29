import json
import queue
import subprocess
import threading
import time

import numpy as np
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .alsa import AlsaError, DigirigAlsaControl, detect_digirig_control
from .ft8 import FT8Worker
from .meter import PCMLevelMeter
from .morseapi import load_morse_rs


class PipelineError(RuntimeError):
    pass


def read_battery_state() -> dict | None:
    """Akkustand aus sysfs; None ohne Akku oder ohne Rechte.
    Rueckgabe: {"percent": int, "status": str, "name": str}."""
    try:
        bats = sorted(p for p in Path("/sys/class/power_supply").iterdir()
                      if p.name.upper().startswith("BAT"))
    except OSError:
        return None
    for bat in bats:
        try:
            percent = int((bat / "capacity").read_text().strip())
            status = (bat / "status").read_text().strip()
            return {"percent": percent, "status": status, "name": bat.name}
        except (OSError, ValueError):
            continue
    return None


@dataclass
class PipelineConfig:
    root: Path
    source: str | None = None
    rate: int = 48000
    channels: int = 1
    output_dir: Path = Path("recordings")
    decoded_dir: Path = Path("decoded")
    log_dir: Path = Path("logs")
    segment_seconds: int = 1800
    decode: bool = True
    dual_decode: bool = False
    lock_freq: float = 700.0
    morse_binary: Path = Path("bin/morse")
    codes: str = "ham"
    max_misfit: float = 0.04
    auto_max_misfit: float = 0.14
    freq: float | None = None
    wpm: float | None = None
    carrier: float | None = None
    gain: int | None = None
    agc: bool | None = None
    alsa_card: int | None = None
    bandscan: bool = True
    scan_window_s: float = 40.0
    scan_interval_s: float = 10.0
    scan_rate: int = 8000
    scan_max_channels: int = 6
    ft8: bool = True
    aprs: bool = True
    qth_lat: float | None = None
    qth_lon: float | None = None


def list_pipewire_sources() -> list[dict]:
    proc = subprocess.run(
        ["pactl", "list", "short", "sources"],
        text=True,
        capture_output=True,
        timeout=5,
    )
    if proc.returncode != 0:
        raise PipelineError(proc.stderr.strip() or "pactl konnte Quellen nicht auflisten")
    sources = []
    for line in proc.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            sources.append({"index": parts[0], "name": parts[1], "line": line})
    return sources


def resolve_source(requested: str | None = None) -> str:
    sources = list_pipewire_sources()
    names = [entry["name"] for entry in sources]
    if requested:
        if requested in names:
            return requested
        matches = [name for name in names if requested.lower() in name.lower()]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            choices = "\n".join(matches)
            raise PipelineError(f"Quellenname '{requested}' ist mehrdeutig:\n{choices}")
        raise PipelineError(f"PipeWire-Quelle '{requested}' wurde nicht gefunden")

    def score(name: str) -> int:
        lower = name.lower()
        value = 0
        if lower.startswith("alsa_input."):
            value += 10
        if "usb-c-media" in lower:
            value += 20
        if "usb_audio_device" in lower or "usb-audio" in lower:
            value += 5
        if "mono-fallback" in lower:
            value += 5
        if "monitor" in lower:
            value -= 100
        return value

    candidates = sorted(((score(entry["name"]), entry["name"]) for entry in sources), reverse=True)
    if candidates and candidates[0][0] > 0:
        return candidates[0][1]
    available = "\n".join(entry["line"] for entry in sources)
    raise PipelineError("Keine USB-Audioquelle gefunden. Verfügbare Quellen:\n" + available)


def _program_version(command: list[str]) -> str:
    try:
        proc = subprocess.run(command, text=True, capture_output=True, timeout=5)
        line = (proc.stdout or proc.stderr).splitlines()
        return line[0] if line else "unbekannt"
    except Exception as exc:
        return f"nicht ermittelbar: {exc}"


class CWPipeline:
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.root = config.root.resolve()
        for name in ("output_dir", "decoded_dir", "log_dir"):
            path = getattr(self.config, name)
            if not path.is_absolute():
                setattr(self.config, name, self.root / path)
        self.events: queue.Queue[dict] = queue.Queue()
        self.stop_event = threading.Event()
        self.archive_q: queue.Queue[bytes | None] = queue.Queue(maxsize=240)
        self.meter = PCMLevelMeter(config.rate)
        self.alsa_control: DigirigAlsaControl | None = None
        self.capture_proc: subprocess.Popen | None = None
        self.archive_proc: subprocess.Popen | None = None
        self.archive_path: Path | None = None
        self.archive_segment_bytes = 0
        self.archive_stream_start_bytes = 0
        self.archive_failed = False
        self.archive_log_file = None
        self.archive_files: list[dict] = []
        self.morse_rs = load_morse_rs(self.root) if config.decode else None
        self.decoder_backend = "python" if self.morse_rs is not None else "cli"
        self.decoders: dict[str, dict] = {}
        self.decoder_specs: list[dict] = []
        self.decoder_stdout_threads: list[threading.Thread] = []
        self.threads: list[threading.Thread] = []
        self.capture_thread: threading.Thread | None = None
        self.archive_thread: threading.Thread | None = None
        self._sentinel_lock = threading.Lock()
        self._sentinels_sent = False
        self._gain_lock = threading.Lock()
        self._files_closed = False
        self.bytes_captured = 0
        self.archive_bytes_written = 0
        self.decoder_bytes_written = 0
        self.decoder_chunks_dropped = 0
        self.started_monotonic = 0.0
        self.started_wall: datetime | None = None
        self.stamp = ""
        self.source = ""
        self.meta_path: Path | None = None
        self.events_file = None
        self.text_files: dict[str, object] = {}
        self.text_paths: dict[str, Path] = {}
        self.events_path: Path | None = None
        self.text_path: Path | None = None
        self.bandscan_thread: threading.Thread | None = None
        self.ft8: FT8Worker | None = None
        self.capture_epoch0: float | None = None
        ring_seconds = max(float(config.scan_window_s) + 15.0, 30.0)
        self.ring = np.zeros(int(config.rate * ring_seconds), dtype=np.int16)
        self.ring_samples_written = 0
        self.ring_lock = threading.Lock()
        self._scan_lowpass = None

    def emit(self, event_type: str, **data) -> None:
        event = {
            "type": event_type,
            "wall_time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            **data,
        }
        self.events.put(event)

    def log_event(self, kind: str, **data) -> None:
        """Ein Freitext-Ereignis (z.B. manuell gesetzte QRG) ins JSONL und in
        die GUI-Queue stellen — komplementaer zu den Thread-internen Writes."""
        event = {
            "kind": kind,
            "wall_time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            **data,
        }
        if self.events_file is not None:
            try:
                self.events_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
            except Exception:
                pass
        self.events.put(event)

    def start(self) -> None:
        if self.capture_proc is not None:
            raise PipelineError("Pipeline läuft bereits")
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        self.config.decoded_dir.mkdir(parents=True, exist_ok=True)
        self.config.log_dir.mkdir(parents=True, exist_ok=True)
        self.started_wall = datetime.now().astimezone()
        self.started_monotonic = time.monotonic()
        self.stamp = self.started_wall.strftime("%Y-%m-%d_%H-%M-%S")
        self.source = resolve_source(self.config.source)

        try:
            self.alsa_control = detect_digirig_control(self.config.alsa_card)
        except Exception:
            self.alsa_control = None

        alsa_state = self._apply_initial_alsa_settings()
        self._open_decode_logs()
        self._open_archive_log()
        self._write_metadata(alsa_state)

        try:
            if self.config.decode:
                self._spawn_decoders()
            self._start_writer_threads()
            self._start_bandscan()
            self._start_ft8()
            self._start_aprs()
            bat_thread = threading.Thread(target=self._battery_loop, name="battery", daemon=True)
            bat_thread.start()
            self.threads.append(bat_thread)
            self._spawn_capture()
        except Exception:
            self.stop()
            raise

        self.emit(
            "pipeline_started",
            source=self.source,
            rate=self.config.rate,
            archive_pattern=str(self._archive_pattern()),
            decoding=self.config.decode,
        )

    def _apply_initial_alsa_settings(self) -> dict:
        state = {"detected": False}
        if self.alsa_control is None:
            return state
        state.update(
            {
                "detected": True,
                "card": self.alsa_control.card,
                "capture_numid": self.alsa_control.capture_numid,
                "capture_min": self.alsa_control.capture_min,
                "capture_max": self.alsa_control.capture_max,
            }
        )
        try:
            if self.config.agc is not None:
                self.alsa_control.set_agc(self.config.agc)
            if self.config.gain is not None:
                self.alsa_control.set_capture(self.config.gain)
            state["capture_value"] = self.alsa_control.get_capture()
            state["agc"] = self.alsa_control.get_agc()
        except AlsaError as exc:
            state["error"] = str(exc)
            self.emit("warning", message=f"ALSA-Einstellung fehlgeschlagen: {exc}")
        return state

    def _open_decode_logs(self) -> None:
        self.events_path = self.config.decoded_dir / f"cw-events-{self.stamp}.jsonl"
        self.events_file = self.events_path.open("w", encoding="utf-8", buffering=1)

    def _open_archive_log(self) -> None:
        path = self.config.log_dir / f"ffmpeg-archive-{self.stamp}.log"
        self.archive_log_file = path.open("a", encoding="utf-8", buffering=1)

    def _write_metadata(self, alsa_state: dict) -> None:
        self.meta_path = self.config.log_dir / f"cw-session-{self.stamp}.json"
        decoder_specs = self._make_decoder_specs() if self.config.decode else []
        decode_logs = {
            spec["id"]: str(self.config.decoded_dir / f"cw-text-{self.stamp}-{spec['id']}.txt")
            for spec in decoder_specs
        }
        primary_decode_log = decode_logs.get("auto") or next(iter(decode_logs.values()), None)
        metadata = {
            "started_local": self.started_wall.isoformat(timespec="seconds"),
            "source": self.source,
            "capture": {
                "program": "pw-record",
                "format": "s16le",
                "sample_rate_hz": self.config.rate,
                "channels": self.config.channels,
                "chunk_bytes": 8192,
            },
            "archive": {
                "container_codec": "FLAC",
                "lossless": True,
                "note": "FLAC komprimiert verlustfrei; die PCM-Samples sind nach Dekodierung bitidentisch zum Capture-Strom. Jedes Segment wird als eigener ffmpeg-Prozess sauber abgeschlossen, damit Laufzeit-Header stimmen.",
                "segment_seconds": self.config.segment_seconds,
                "filename_pattern": str(self._archive_pattern()),
            },
            "decoder": {
                "enabled": self.config.decode,
                "program": str(self.config.morse_binary),
                "version": _program_version([str(self.config.morse_binary), "--version"]) if self.config.decode else None,
                "codes": self.config.codes,
                "backend": self.decoder_backend,
                "python_version": getattr(self.morse_rs, "__version__", None) if self.morse_rs is not None else None,
                "max_misfit": self.config.max_misfit,
                "auto_max_misfit": self.config.auto_max_misfit,
                "freq": self.config.freq,
                "carrier": self.config.carrier,
                "wpm": self.config.wpm,
                "dual": self.config.dual_decode,
                "lock_freq": self.config.lock_freq,
                "instances": decoder_specs,
            },
            "ft8": {
                "enabled": self.config.ft8,
                "binary": "vendor/ft8_lib/decode_ft8",
                "slot_seconds": 15,
                "log": str(self.config.decoded_dir / f"ft8-log-{self.stamp}.txt") if self.config.ft8 else None,
            },
            "alsa": alsa_state,
            "versions": {
                "ffmpeg": _program_version(["ffmpeg", "-version"]),
                "pw-record": _program_version(["pw-record", "--version"]),
            },
            "decode_log": primary_decode_log,
            "decode_logs": decode_logs,
            "event_log": str(self.events_path),
        }
        self.meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    def _archive_pattern(self) -> Path:
        return self.config.output_dir / "cw-<YYYY-MM-DD_HH-MM-SS>.flac"

    def _spawn_capture(self) -> None:
        cmd = [
            "pw-record",
            "--target",
            self.source,
            "--raw",
            "--format",
            "s16",
            "--rate",
            str(self.config.rate),
            "--channels",
            str(self.config.channels),
            "-",
        ]
        self.capture_proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=0,
            cwd=self.root,
            start_new_session=True,
        )
        self.capture_thread = threading.Thread(target=self._capture_loop, name="capture", daemon=True)
        self.capture_thread.start()
        self._start_stderr_reader(self.capture_proc, "pw-record")

    def _new_archive_path(self) -> Path:
        stamp = datetime.now().astimezone().strftime("%Y-%m-%d_%H-%M-%S")
        base = self.config.output_dir / f"cw-{stamp}"
        candidate = base.with_suffix(".flac")
        counter = 1
        while candidate.exists():
            candidate = base.with_name(f"{base.name}-{counter:02d}").with_suffix(".flac")
            counter += 1
        return candidate

    def _spawn_archive_segment(self) -> None:
        if self.archive_proc is not None:
            self._close_archive_segment()
        path = self._new_archive_path()
        cmd = [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "warning",
            "-f",
            "s16le",
            "-ar",
            str(self.config.rate),
            "-ac",
            str(self.config.channels),
            "-i",
            "pipe:0",
            "-c:a",
            "flac",
            "-compression_level",
            "8",
            "-y",
            str(path),
        ]
        self.archive_proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=self.archive_log_file or subprocess.DEVNULL,
            bufsize=0,
            cwd=self.root,
            start_new_session=True,
        )
        self.archive_path = path
        self.archive_segment_bytes = 0
        self.emit("archive_segment_started", path=str(path))

    def _close_archive_segment(self) -> None:
        proc = self.archive_proc
        path = self.archive_path
        if proc is None or path is None:
            return
        try:
            if proc.stdin is not None and proc.poll() is None:
                proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        try:
            rc = proc.wait(timeout=25)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                rc = proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                rc = proc.wait(timeout=5)
        size = path.stat().st_size if path.exists() else 0
        bytes_per_second = self.config.rate * 2 * self.config.channels
        start_bytes = self.archive_stream_start_bytes
        end_bytes = start_bytes + self.archive_segment_bytes
        info = {
            "path": str(path),
            "segment_index": len(self.archive_files),
            "pcm_bytes": self.archive_segment_bytes,
            "file_bytes": size,
            "stream_start_byte": start_bytes,
            "stream_end_byte": end_bytes,
            "stream_start_s": start_bytes / bytes_per_second,
            "stream_end_s": end_bytes / bytes_per_second,
            "returncode": rc,
        }
        self.archive_files.append(info)
        self.emit("archive_segment_finished", **info)
        if rc != 0:
            self.archive_failed = True
            self.emit("error", message=f"ffmpeg endete für {path.name} mit Status {rc}")
        self.archive_proc = None
        self.archive_path = None
        self.archive_segment_bytes = 0

    def _archive_writer_loop(self) -> None:
        written_total = 0
        bytes_per_sample = 2 * self.config.channels
        segment_limit = self.config.segment_seconds * self.config.rate * bytes_per_sample
        try:
            while True:
                chunk = self.archive_q.get()
                if chunk is None:
                    break
                offset = 0
                while offset < len(chunk):
                    if self.archive_failed:
                        break
                    if self.archive_proc is None:
                        self.archive_stream_start_bytes = written_total
                        self._spawn_archive_segment()
                    capacity = segment_limit - self.archive_segment_bytes
                    part = chunk[offset : offset + capacity]
                    try:
                        assert self.archive_proc is not None and self.archive_proc.stdin is not None
                        if self.archive_proc.poll() is not None:
                            raise BrokenPipeError("ffmpeg ist nicht mehr aktiv")
                        self.archive_proc.stdin.write(part)
                        self.archive_segment_bytes += len(part)
                        written_total += len(part)
                    except (BrokenPipeError, OSError, AssertionError) as exc:
                        self.archive_failed = True
                        self.emit("error", message=f"Archivierung fehlgeschlagen; Aufnahme dieser Datei verloren: {exc}")
                        break
                    offset += len(part)
                    if self.archive_segment_bytes >= segment_limit:
                        self._close_archive_segment()
                if self.archive_failed:
                    continue
        finally:
            try:
                self._close_archive_segment()
            except Exception as exc:
                self.emit("error", message=f"Archiv-Segment konnte nicht abgeschlossen werden: {exc}")
            self.archive_bytes_written = written_total
            self.emit("process_exit", process="archive", returncode=1 if self.archive_failed else 0, bytes_written=written_total)

    def _make_decoder_specs(self) -> list[dict]:
        if self.config.dual_decode:
            lock = float(self.config.lock_freq)
            return [
                {"id": "auto", "label": "Auto ungeprüft", "freq": None, "max_misfit": self.config.auto_max_misfit},
                {"id": "lock", "label": f"{lock:g} Hz streng", "freq": lock, "max_misfit": self.config.max_misfit},
            ]
        if self.config.freq is not None:
            return [{"id": "lock", "label": f"{self.config.freq:g} Hz", "freq": self.config.freq, "max_misfit": self.config.max_misfit}]
        return [{"id": "auto", "label": "Auto", "freq": None, "max_misfit": self.config.auto_max_misfit}]

    def _spawn_decoders(self) -> None:
        self.decoder_specs = self._make_decoder_specs()
        use_python = self.morse_rs is not None
        binary = self.config.morse_binary
        if not use_python:
            if not binary.is_absolute():
                binary = self.root / binary
            if not binary.exists():
                raise PipelineError(f"morse-Binary nicht gefunden: {binary}")
            self.emit("warning", message="Python-Bindings von morse-rs nicht verfügbar; CLI-Fallback ohne max_misfit-Filter")
        for spec in self.decoder_specs:
            proc = None
            if not use_python:
                cmd = [
                    str(binary),
                    "stream",
                    "--raw",
                    "--rate",
                    str(self.config.rate),
                    "--format",
                    "s16le",
                    "--chunk-ms",
                    "20",
                ]
                if self.config.codes:
                    cmd += ["--codes", self.config.codes]
                if spec.get("freq") is not None:
                    cmd += ["--freq", str(spec["freq"])]
                elif self.config.carrier is not None:
                    cmd += ["--carrier", str(self.config.carrier)]
                if self.config.wpm is not None:
                    cmd += ["--wpm", str(self.config.wpm)]
                cmd += ["-"]
                proc = subprocess.Popen(
                    cmd,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=0,
                    cwd=self.root,
                    start_new_session=True,
                )
            state = {
                "spec": spec,
                "backend": "python" if use_python else "cli",
                "proc": proc,
                "queue": queue.Queue(maxsize=120),
                "bytes_written": 0,
                "chunks_dropped": 0,
                "writer_thread": None,
                "stdout_thread": None,
            }
            self.decoders[spec["id"]] = state
            text_path = self.config.decoded_dir / f"cw-text-{self.stamp}-{spec['id']}.txt"
            self.text_paths[spec["id"]] = text_path
            self.text_files[spec["id"]] = text_path.open("w", encoding="utf-8", buffering=1)
            if self.text_path is None or spec["id"] == "auto":
                self.text_path = text_path
            if proc is not None:
                stdout_thread = threading.Thread(
                    target=self._decoder_stdout_loop,
                    args=(spec["id"],),
                    name=f"decoder-json-{spec['id']}",
                    daemon=True,
                )
                state["stdout_thread"] = stdout_thread
                stdout_thread.start()
                self.decoder_stdout_threads.append(stdout_thread)
                self._start_stderr_reader(proc, f"morse-{spec['id']}")

    def _start_writer_threads(self) -> None:
        self.archive_thread = threading.Thread(
            target=self._archive_writer_loop,
            name="archive-writer",
            daemon=True,
        )
        self.archive_thread.start()
        self.threads.append(self.archive_thread)
        for decoder_id, state in self.decoders.items():
            if state["backend"] == "python":
                writer_thread = threading.Thread(
                    target=self._api_decoder_loop,
                    args=(decoder_id,),
                    name=f"decoder-writer-{decoder_id}",
                    daemon=True,
                )
            else:
                writer_thread = threading.Thread(
                    target=self._writer_loop,
                    args=(state["proc"], state["queue"], f"decoder:{decoder_id}"),
                    name=f"decoder-writer-{decoder_id}",
                    daemon=True,
                )
            state["writer_thread"] = writer_thread
            writer_thread.start()
            self.threads.append(writer_thread)

    def _start_stderr_reader(self, proc: subprocess.Popen, name: str) -> None:
        thread = threading.Thread(target=self._stderr_loop, args=(proc, name), name=f"{name}-stderr", daemon=True)
        thread.start()
        self.threads.append(thread)

    def _start_bandscan(self) -> None:
        if not (self.config.decode and self.config.bandscan and self.morse_rs is not None):
            return
        self.bandscan_thread = threading.Thread(target=self._bandscan_loop, name="bandscan", daemon=True)
        self.bandscan_thread.start()
        self.threads.append(self.bandscan_thread)

    def _battery_loop(self) -> None:
        """Alle 30 s Akkustand ins Ereignislog — korreliert Spaeter mit
        Stoermessungen (Ladezustand vs. Stoerverhalten des Adapters)."""
        while not self.stop_event.is_set():
            state = read_battery_state()
            if state is not None:
                event = {
                    "kind": "battery",
                    "wall_time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    **state,
                }
                try:
                    if self.events_file is not None:
                        self.events_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
                except OSError:
                    pass
                self.emit("battery", event=event)
            if self.stop_event.wait(30.0):
                break

    def _start_ft8(self) -> None:
        if not self.config.ft8:
            return
        try:
            self.ft8 = FT8Worker(self)
        except Exception as exc:
            self.ft8 = None
            self.emit("warning", message=f"FT8 deaktiviert: {exc}")
            return
        self.ft8.start()
        self.threads.append(self.ft8.thread)

    def _start_aprs(self) -> None:
        if not self.config.aprs:
            return
        try:
            from .aprs import APRSDecoder
            self._aprs = APRSDecoder()
        except Exception as exc:
            self._aprs = None
            self.emit("warning", message=f"APRS deaktiviert: {exc}")
            return
        self._aprs_pos = self.ring_samples_written
        self.aprs_thread = threading.Thread(target=self._aprs_loop, name="aprs", daemon=True)
        self.aprs_thread.start()
        self.threads.append(self.aprs_thread)

    def _aprs_loop(self) -> None:
        """Speist neuen Ringpuffer-Inhalt kontinuierlich in den AFSK-Demod;
        dekodierte AX.25/APRS-Frames gehen als `aprs`-Events ins JSONL.
        Laueft leise mit — findet nur was, wenn das Geraet auf dem
        APRS-Kanal steht (ZL: 144.640 MHz FM)."""
        while not self.stop_event.wait(0.2):
            total = self.ring_samples_written
            if total <= self._aprs_pos:
                continue
            count = min(total - self._aprs_pos, int(self.config.rate * 0.5))
            start = total - count
            if start > self._aprs_pos:          # pufferueberlauf -> anschluss nehmen
                self._aprs_pos = start
            samples = self.ring_slice(self._aprs_pos, count)
            if samples is None:
                self._aprs_pos = total
                continue
            self._aprs_pos += count
            try:
                events = self._aprs.feed(samples)
            except Exception as exc:
                self.emit("warning", message=f"APRS-Dekodierung fehlgeschlagen: {exc}")
                continue
            for ev in events:
                event = {
                    "kind": "aprs",
                    "wall_time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
                    **ev,
                }
                try:
                    if self.events_file is not None:
                        self.events_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
                except OSError:
                    pass
                self.emit("aprs", event=event)

    def ring_epoch_reanchor(self, now: float, max_lag_s: float = 3.0) -> float | None:
        """Wanduhr-Anker des Ringpuffers ggf. neu setzen.

        Nach Suspend/Resume bleibt ring_samples_written um die Schlafdauer
        hinter der Wanduhr-Erwartung (now - capture_epoch0) zurueck; ohne
        Neuankerung landen wanduhrgenaue Slots (FT8) dauerhaft ausserhalb
        des Puffers. Gibt die erkannte Luecke in Sekunden zurueck, sonst None.
        """
        if self.capture_epoch0 is None:
            return None
        with self.ring_lock:
            total = self.ring_samples_written
        lag = (now - self.capture_epoch0) - total / float(self.config.rate)
        if lag > max_lag_s:
            self.capture_epoch0 = now - total / float(self.config.rate)
            return lag
        return None

    def ring_slice(self, start_sample: int, count: int) -> np.ndarray | None:
        """Absoluter Schnitt aus dem Ringpuffer (fuer wanduhrgenaue FT8-Slots)."""
        size = len(self.ring)
        with self.ring_lock:
            total = self.ring_samples_written
            if start_sample < total - size or start_sample + count > total:
                return None
            pos = start_sample % size
            first = min(count, size - pos)
            out = self.ring[pos:pos + first].copy()
            if first < count:
                out = np.concatenate([out, self.ring[:count - first]])
            return out

    def _ring_write(self, chunk: bytes) -> None:
        if len(chunk) % 2:
            chunk = chunk[:-1]
        if not chunk:
            return
        samples = np.frombuffer(chunk, dtype=np.int16)
        n = len(samples)
        size = len(self.ring)
        with self.ring_lock:
            pos = self.ring_samples_written % size
            first = min(n, size - pos)
            self.ring[pos:pos + first] = samples[:first]
            if first < n:
                self.ring[0:n - first] = samples[first:]
            self.ring_samples_written += n

    def _ring_snapshot(self, seconds: float) -> np.ndarray:
        size = len(self.ring)
        with self.ring_lock:
            total = min(self.ring_samples_written, size)
            want = min(int(seconds * self.config.rate), total)
            if want <= 0:
                return np.empty(0, dtype=np.int16)
            end = self.ring_samples_written % size
            start = (end - want) % size
            if start < end:
                return self.ring[start:end].copy()
            return np.concatenate([self.ring[start:], self.ring[:end]])

    def _scan_resample(self, samples: np.ndarray) -> np.ndarray:
        factor = self.config.rate // self.config.scan_rate
        if factor <= 1 or len(samples) < factor * 2:
            return samples.astype(np.int16, copy=False)
        n = len(samples)
        nout = n // factor
        keep = nout // 2 + 1
        spectrum = np.fft.rfft(samples.astype(np.float32), n=n)
        if self._scan_lowpass is None or len(self._scan_lowpass) != keep:
            taper = np.ones(keep, dtype=np.float32)
            edge = max(1, keep // 10)
            taper[keep - edge:] = np.cos(np.linspace(0, np.pi / 2, edge)) ** 2
            self._scan_lowpass = taper
        truncated = spectrum[:keep] * self._scan_lowpass
        out = np.fft.irfft(truncated, n=2 * (keep - 1)) / factor
        return np.clip(np.round(out), -32768, 32767).astype(np.int16)

    def _bandscan_loop(self) -> None:
        assert self.morse_rs is not None
        while not self.stop_event.wait(float(self.config.scan_interval_s)):
            avail_s = min(self.ring_samples_written / float(self.config.rate), float(self.config.scan_window_s))
            if avail_s < 12.0:
                continue
            samples = self._ring_snapshot(avail_s)
            if len(samples) < int(self.config.rate * 5):
                continue
            try:
                scan = self._scan_resample(samples)
                start_time = time.perf_counter()
                channels = self.morse_rs.decode_channels(
                    scan,
                    self.config.scan_rate,
                    channels={"top_n": {"n": int(self.config.scan_max_channels), "min_snr_db": 6}},
                )
                scan_ms = (time.perf_counter() - start_time) * 1000.0
            except Exception as exc:
                self.emit("warning", message=f"Bandscan fehlgeschlagen: {exc}")
                continue
            end_s = self.ring_samples_written / float(self.config.rate)
            out = []
            for ch in channels:
                result = ch.get("result") or {}
                out.append({
                    "freq_hz": round(float(ch.get("freq_hz", 0.0)), 1),
                    "snr_db": round(float(ch.get("snr_db", 0.0)), 1),
                    "text": str(result.get("text", "")),
                })
            event = {
                "kind": "bandscan",
                "channels": out,
                "window_s": round(avail_s, 1),
                "start_s": round(end_s - avail_s, 2),
                "end_s": round(end_s, 2),
                "scan_ms": round(scan_ms, 1),
                "wall_time": datetime.now().astimezone().isoformat(timespec="milliseconds"),
            }
            try:
                if self.events_file is not None:
                    self.events_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
            except OSError:
                pass
            self.emit("bandscan", event=event)

    def _capture_loop(self) -> None:
        assert self.capture_proc is not None and self.capture_proc.stdout is not None
        try:
            while not self.stop_event.is_set():
                chunk = self.capture_proc.stdout.read(8192)
                if not chunk:
                    break
                if self.capture_epoch0 is None:
                    # wanduhr-anker des ersten samples: basis der FT8-slotabbildung
                    self.capture_epoch0 = time.time()
                self.bytes_captured += len(chunk)
                self.archive_q.put(chunk)
                self._ring_write(chunk)
                for decoder_id, state in self.decoders.items():
                    try:
                        state["queue"].put_nowait(chunk)
                    except queue.Full:
                        state["chunks_dropped"] += 1
                        self.decoder_chunks_dropped = sum(item["chunks_dropped"] for item in self.decoders.values())
                        if self.decoder_chunks_dropped % 50 == 1:
                            self.emit(
                                "warning",
                                message=f"Dekoder-Puffer voll bei {decoder_id}; insgesamt {self.decoder_chunks_dropped} Audio-Chunks für Dekodierung übersprungen (Aufnahme läuft weiter)",
                            )
                stats = self.meter.process(chunk)
                self.emit("level", **stats)
        except Exception as exc:
            self.emit("error", message=f"Capture-Fehler: {exc}")
        finally:
            self._finish_input_queues()
            self.emit("capture_ended", bytes_captured=self.bytes_captured)

    def _writer_loop(self, proc: subprocess.Popen, data_q: queue.Queue, name: str) -> None:
        written = 0
        try:
            while True:
                chunk = data_q.get()
                if chunk is None:
                    break
                if proc.poll() is not None:
                    continue
                try:
                    if proc.stdin is not None:
                        proc.stdin.write(chunk)
                        written += len(chunk)
                except (BrokenPipeError, OSError) as exc:
                    self.emit("error", message=f"{name}: Schreiben fehlgeschlagen: {exc}")
                    continue
        finally:
            try:
                if proc.stdin is not None and proc.poll() is None:
                    proc.stdin.close()
            except (BrokenPipeError, OSError):
                pass
            try:
                rc = proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    rc = proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    rc = proc.wait(timeout=5)
            if name == "archive":
                self.archive_bytes_written = written
            elif name.startswith("decoder:"):
                decoder_id = name.split(":", 1)[1]
                if decoder_id in self.decoders:
                    self.decoders[decoder_id]["bytes_written"] = written
                self.decoder_bytes_written = sum(item["bytes_written"] for item in self.decoders.values())
            self.emit("process_exit", process=name, returncode=rc, bytes_written=written)

    def _stderr_loop(self, proc: subprocess.Popen, name: str) -> None:
        if proc.stderr is None:
            return
        for raw in iter(proc.stderr.readline, b""):
            line = raw.decode(errors="replace").rstrip()
            if line:
                self.emit("process_stderr", process=name, line=line)

    def _record_decoder_event(self, decoder_id: str, event: dict) -> None:
        event = dict(event)
        event["wall_time"] = datetime.now().astimezone().isoformat(timespec="milliseconds")
        event["decoder_id"] = decoder_id
        try:
            if self.events_file is not None:
                self.events_file.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
            text_file = self.text_files.get(decoder_id)
            if event.get("kind") == "final" and text_file is not None:
                text_file.write(str(event.get("text", "")))
                text_file.flush()
        except OSError as exc:
            self.emit("error", message=f"Dekoder-Log konnte nicht geschrieben werden: {exc}")
        self.emit("decoder", event=event)

    def _api_decoder_loop(self, decoder_id: str) -> None:
        state = self.decoders.get(decoder_id)
        if state is None or self.morse_rs is None:
            return
        spec = state["spec"]
        returncode = 0
        try:
            priors = {}
            if self.config.wpm is not None:
                priors["wpm"] = self.config.wpm
            if spec.get("freq") is None and self.config.carrier is not None:
                priors["carrier_hz"] = self.config.carrier
            codes = []
            if self.config.codes and self.config.codes.lower() != "none":
                codes = [part.strip() for part in self.config.codes.split(",") if part.strip()]
            kwargs = {
                "codes": codes,
                "max_misfit": float(spec.get("max_misfit", self.config.max_misfit)),
            }
            if spec.get("freq") is not None:
                kwargs["pin_hz"] = float(spec["freq"])
            decoder = self.morse_rs.StreamDecoder(self.config.rate, priors or None, **kwargs)
            while True:
                chunk = state["queue"].get()
                if chunk is None:
                    break
                if not chunk:
                    continue
                state["bytes_written"] += len(chunk)
                stream_t = state["bytes_written"] / float(2 * self.config.rate)
                for event in decoder.push(chunk, dtype="i16"):
                    event.setdefault("t", round(stream_t, 3))
                    self._record_decoder_event(decoder_id, event)
            stream_t = state["bytes_written"] / float(2 * self.config.rate)
            for event in decoder.flush():
                event.setdefault("t", round(stream_t, 3))
                self._record_decoder_event(decoder_id, event)
        except Exception as exc:
            returncode = 1
            self.emit("error", message=f"Python-Dekoder {decoder_id} fehlgeschlagen: {exc}")
        finally:
            self.decoder_bytes_written = sum(item["bytes_written"] for item in self.decoders.values())
            self.emit("process_exit", process=f"decoder:{decoder_id}", returncode=returncode, bytes_written=state["bytes_written"])
            self.emit("decoder_stream_ended", decoder_id=decoder_id)

    def _decoder_stdout_loop(self, decoder_id: str) -> None:
        state = self.decoders.get(decoder_id)
        if state is None:
            return
        proc = state["proc"]
        assert proc is not None and proc.stdout is not None
        try:
            for raw in iter(proc.stdout.readline, b""):
                line = raw.decode(errors="replace").strip()
                if not line:
                    continue
                try:
                    event = json.loads(line)
                except json.JSONDecodeError:
                    event = {"kind": "unparsed", "line": line}
                self._record_decoder_event(decoder_id, event)
        finally:
            self.emit("decoder_stream_ended", decoder_id=decoder_id)

    def _finish_input_queues(self) -> None:
        with self._sentinel_lock:
            if self._sentinels_sent:
                return
            self._sentinels_sent = True
        self.archive_q.put(None)
        for state in self.decoders.values():
            state["queue"].put(None)

    def adjust_gain(self, delta: int) -> int:
        if self.alsa_control is None:
            raise AlsaError("Kein Digirig/CM108-ALSA-Control gefunden")
        with self._gain_lock:
            current = self.alsa_control.get_capture()
            if current is None:
                raise AlsaError("Capture-Gain konnte nicht gelesen werden")
            new_value = self.alsa_control.set_capture(current + delta)
        self.emit("gain", value=new_value, minimum=self.alsa_control.capture_min, maximum=self.alsa_control.capture_max)
        return new_value

    def gain_status(self) -> dict | None:
        if self.alsa_control is None:
            return None
        try:
            return {
                "card": self.alsa_control.card,
                "value": self.alsa_control.get_capture(),
                "minimum": self.alsa_control.capture_min,
                "maximum": self.alsa_control.capture_max,
                "agc": self.alsa_control.get_agc(),
            }
        except AlsaError:
            return None

    def stop(self) -> None:
        self.stop_event.set()
        if self.capture_proc is not None and self.capture_proc.poll() is None:
            self.capture_proc.terminate()
            try:
                self.capture_proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.capture_proc.kill()
                self.capture_proc.wait(timeout=3)

        if self.capture_thread is not None:
            self.capture_thread.join(timeout=8)
        self._finish_input_queues()

        for thread in list(self.threads):
            if thread.name == "archive-writer" or thread.name.startswith("decoder-writer"):
                thread.join(timeout=25)

        for thread in list(self.decoder_stdout_threads):
            thread.join(timeout=5)

        if self.ft8 is not None:
            self.ft8.close()

        if not self._files_closed:
            self._files_closed = True
            handles = [self.events_file, self.archive_log_file, *self.text_files.values()]
            for handle in handles:
                try:
                    if handle is not None:
                        handle.close()
                except OSError:
                    pass

        if self.meta_path is not None and self.started_wall is not None:
            try:
                metadata = json.loads(self.meta_path.read_text(encoding="utf-8"))
                metadata["ended_local"] = datetime.now().astimezone().isoformat(timespec="seconds")
                metadata["bytes_captured"] = self.bytes_captured
                metadata["archive_bytes_written"] = self.archive_bytes_written
                metadata["archive_files"] = self.archive_files
                metadata["decoder_bytes_written"] = sum(item["bytes_written"] for item in self.decoders.values())
                metadata["decoder_chunks_dropped"] = sum(item["chunks_dropped"] for item in self.decoders.values())
                metadata["decoder_detail"] = {
                    decoder_id: {
                        "label": state["spec"].get("label"),
                        "bytes_written": state["bytes_written"],
                        "chunks_dropped": state["chunks_dropped"],
                        "text_log": str(self.text_paths.get(decoder_id, "")),
                    }
                    for decoder_id, state in self.decoders.items()
                }
                metadata["clip_samples_total"] = self.meter.clipped_samples_total
                self.meta_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            except Exception:
                pass
        self.emit("pipeline_stopped")
