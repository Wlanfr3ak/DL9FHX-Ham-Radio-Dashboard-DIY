import argparse
import queue
import signal
import sys
import threading
import time
from pathlib import Path

from .gui import LiveGui
from .pipeline import CWPipeline, PipelineConfig, PipelineError, list_pipewire_sources

ROOT = Path(__file__).resolve().parent.parent


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cw-live",
        description="Digirig/FT-897 CW-Aufnahme (FLAC, verlustfrei) mit Live-Pegel und morse-rs-Dekodierung",
    )
    parser.add_argument("--source", help="PipeWire-Quelle oder eindeutiger Teil ihres Namens (Standard: Digirig/C-Media automatisch)")
    parser.add_argument("--list-sources", action="store_true", help="PipeWire-Aufnahmequellen anzeigen und beenden")
    parser.add_argument("--output-dir", type=Path, default=Path("recordings"), help="Verzeichnis für FLAC-Segmente")
    parser.add_argument("--decoded-dir", type=Path, default=Path("decoded"), help="Verzeichnis für Text- und JSONL-Dekoderlogs")
    parser.add_argument("--log-dir", type=Path, default=Path("logs"), help="Verzeichnis für Sitzungs-Metadaten")
    parser.add_argument("--segment-seconds", type=int, default=1800, help="Länge der FLAC-Segmente (Standard: 1800 s)")
    parser.add_argument("--no-decode", action="store_true", help="nur aufnehmen, keinen CW-Decoder starten")
    parser.add_argument("--no-gui", action="store_true", help="ohne kleines Live-Fenster laufen")
    parser.add_argument("--morse-binary", type=Path, default=Path("bin/morse"), help="Pfad zum morse-rs-Binary")
    parser.add_argument("--codes", default="ham", help="morse-rs-Codepacks (Standard: ham; 'none' zum Abschalten)")
    parser.add_argument("--freq", type=float, help="Einzelsdecoder auf diese CW-Tonfrequenz in Hz hart festlegen")
    parser.add_argument("--dual", action="store_true", help="zwei Decoder parallel: freie Suche plus harter Frequenz-Lock")
    parser.add_argument("--lock-freq", type=float, default=700.0, help="Lock-Frequenz des zweiten Decoders im Dual-Betrieb (Standard: 700 Hz)")
    parser.add_argument("--carrier", type=float, help="erwartete Trägerfrequenz als weiche Vorgabe")
    parser.add_argument("--wpm", type=float, help="erwartete Geschwindigkeit als weiche Vorgabe")
    parser.add_argument("--max-misfit", type=float, default=0.04, help="strenger Timing-Misfit für bestätigte Decoder (Standard: 0.04; morse-rs-Default: 0.14)")
    parser.add_argument("--auto-max-misfit", type=float, default=0.14, help="Misfit des ungeprüften Auto-Decoders im Dual-Betrieb (Standard: 0.14)")
    parser.add_argument("--suspicious-wpm", type=float, default=45.0, help="Live-Text oberhalb dieser WPM als fragwürdig markieren (0 abschalten)")
    parser.add_argument("--no-bandscan", action="store_true", help="verzögerte Mehrstations-Nachanalyse abschalten")
    parser.add_argument("--no-ft8", action="store_true", help="FT8-Slot-Dekodierung abschalten")
    parser.add_argument("--no-aprs", action="store_true", help="APRS-AFSK-Dekodierung abschalten")
    parser.add_argument("--qth-lat", type=float, help="eigener Standort (Breitengrad) für Entfernungsanzeige — nie in Repo-Dateien!")
    parser.add_argument("--qth-lon", type=float, help="eigener Standort (Längengrad) für Entfernungsanzeige — nie in Repo-Dateien!")
    parser.add_argument("--scan-window", type=float, default=40.0, help="Bandscan-Analysefenster in Sekunden (Standard: 40)")
    parser.add_argument("--scan-interval", type=float, default=10.0, help="Bandscan-Intervall in Sekunden (Standard: 10)")
    parser.add_argument("--gain", type=int, help="ALSA Mic Capture Volume beim Start setzen (beim CM108 typischerweise 0–35)")
    parser.add_argument("--agc", choices=["on", "off"], help="Digirig/CM108 Auto Gain Control beim Start setzen")
    parser.add_argument("--alsa-card", type=int, help="ALSA-Kartennummer erzwingen")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.list_sources:
        try:
            for entry in list_pipewire_sources():
                print(entry["line"])
        except Exception as exc:
            print(f"Quellen konnten nicht gelesen werden: {exc}", file=sys.stderr)
            return 2
        return 0

    if args.dual and args.freq is not None:
        print("--freq und --dual nicht kombinieren; im Dual-Betrieb bitte --lock-freq verwenden", file=sys.stderr)
        return 2

    config = PipelineConfig(
        root=ROOT,
        source=args.source,
        output_dir=args.output_dir,
        decoded_dir=args.decoded_dir,
        log_dir=args.log_dir,
        segment_seconds=args.segment_seconds,
        decode=not args.no_decode,
        morse_binary=args.morse_binary,
        codes=args.codes,
        freq=args.freq,
        dual_decode=args.dual,
        lock_freq=args.lock_freq,
        carrier=args.carrier,
        wpm=args.wpm,
        max_misfit=args.max_misfit,
        auto_max_misfit=args.auto_max_misfit,
        gain=args.gain,
        agc=None if args.agc is None else args.agc == "on",
        alsa_card=args.alsa_card,
        bandscan=not args.no_bandscan,
        scan_window_s=args.scan_window,
        scan_interval_s=args.scan_interval,
        ft8=not args.no_ft8,
        aprs=not args.no_aprs,
        qth_lat=args.qth_lat,
        qth_lon=args.qth_lon,
    )
    pipeline = CWPipeline(config)
    try:
        pipeline.start()
    except (PipelineError, OSError) as exc:
        print(f"Start fehlgeschlagen: {exc}", file=sys.stderr)
        return 2

    try:
        if args.no_gui:
            return headless_loop(pipeline)
        shutdown_event = threading.Event()
        signal.signal(signal.SIGTERM, lambda _signum, _frame: shutdown_event.set())
        gui = LiveGui(pipeline, shutdown_event, suspicious_wpm=args.suspicious_wpm)
        gui.run()
        return 0
    finally:
        pipeline.stop()


def headless_loop(pipeline: CWPipeline) -> int:
    terminate_requested = threading.Event()

    def terminate(_signum, _frame):
        terminate_requested.set()

    signal.signal(signal.SIGTERM, terminate)
    print("CW-Aufnahme läuft. Strg+C beendet.", flush=True)
    print(f"FLAC-Segmente: {pipeline.config.output_dir}/cw-<datum>_<uhrzeit>.flac", flush=True)
    last_status = 0.0
    capture_ended = False
    try:
        while not capture_ended and not terminate_requested.is_set():
            try:
                item = pipeline.events.get(timeout=0.5)
            except queue.Empty:
                item = None
            if item:
                kind = item.get("type")
                if kind == "decoder":
                    event = item.get("event", {})
                    if event.get("kind") == "final":
                        print(event.get("text", ""), end="", flush=True)
                    elif event.get("kind") == "meta" and event.get("status") in {"ok", "no_signal"}:
                        pass
                elif kind in {"error", "warning"}:
                    print("\n" + item.get("message", "Fehler"), file=sys.stderr, flush=True)
                elif kind == "capture_ended":
                    capture_ended = True
            now = time.monotonic()
            if now - last_status >= 10:
                seconds = pipeline.bytes_captured / 2 / pipeline.config.rate
                print(f"\r[Aufnahme {seconds:7.1f}s, Decoder-Drops {pipeline.decoder_chunks_dropped}] ", end="", flush=True)
                last_status = now
    except KeyboardInterrupt:
        print("\nBeende …", flush=True)
    if terminate_requested.is_set():
        print("\nBeende …", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
