import math
import queue
import tkinter as tk
from tkinter import ttk

from .alsa import AlsaError
from .pipeline import CWPipeline


class Collapsible(ttk.Frame):
    """Einklappbarer Abschnitt: [-]/[+] Schalter + Titel; Inhalt in self.body."""

    def __init__(self, parent: ttk.Frame, title: str, on_toggle=None):
        super().__init__(parent)
        self._on_toggle = on_toggle
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew")
        self._btn = ttk.Button(head, text="[-]", width=4, command=self.toggle)
        self._btn.grid(row=0, column=0, sticky="w")
        ttk.Label(head, text=title, font=("TkDefaultFont", 9, "bold")).grid(row=0, column=1, sticky="w", padx=(5, 0))
        self.body = ttk.Frame(self)
        self.body.grid(row=1, column=0, sticky="nsew")
        self.body.columnconfigure(0, weight=1)
        self.expanded = True

    def toggle(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.body.grid(row=1, column=0, sticky="nsew")
            self._btn.configure(text="[-]")
        else:
            self.body.grid_remove()
            self._btn.configure(text="[+]")
        if self._on_toggle is not None:
            self.after_idle(self._on_toggle)


class DecoderView:
    def __init__(self, parent: ttk.Frame, decoder_id: str, label: str, row: int, hide_uncertain: tk.BooleanVar, compact: bool, suspicious_wpm: float = 45.0):
        self.decoder_id = decoder_id
        self.label = label
        self.hide_uncertain = hide_uncertain
        self.suspicious_wpm = suspicious_wpm
        self.segments: dict[int, dict] = {}
        self.context_tokens: list[dict] = []
        self.stream_confidence = "unknown"
        self.stream_wpm = None
        self.decode_status = tk.StringVar(value="wartet auf Signal")
        self.meta_status = tk.StringVar(value="Ton: — Hz   Speed: — WPM   SNR: — dB")
        self.context_status = tk.StringVar(value="Kontext: noch keine Rufzeichen/Q-Codes erkannt")
        mono_size = 12 if compact else 13
        text_height = 5 if compact else 8

        self.frame = ttk.LabelFrame(parent, text=f"Decoder: {label}", padding=4)
        self.frame.grid(row=row, column=0, sticky="nsew", pady=(0, 4))
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(1, weight=1)
        parent.rowconfigure(row, weight=1)

        header = ttk.Frame(self.frame)
        header.grid(row=0, column=0, sticky="ew")
        header.columnconfigure(0, weight=1)
        ttk.Label(header, textvariable=self.decode_status, font=("TkDefaultFont", 9, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(header, textvariable=self.meta_status, font=("TkDefaultFont", 8)).grid(row=0, column=1, sticky="e")

        text_frame = ttk.Frame(self.frame)
        text_frame.grid(row=1, column=0, sticky="nsew", pady=(3, 2))
        text_frame.columnconfigure(0, weight=1)
        text_frame.rowconfigure(0, weight=1)
        self.text = tk.Text(
            text_frame,
            height=text_height,
            wrap="word",
            font=("DejaVu Sans Mono", mono_size),
            bg="#101418",
            fg="#eeeeee",
            insertbackground="#eeeeee",
            relief=tk.FLAT,
            padx=8,
            pady=6,
        )
        scroll = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=self.text.yview)
        self.text.configure(yscrollcommand=scroll.set, state=tk.DISABLED)
        self.text.tag_configure("final", foreground="#f0f0f0")
        self.text.tag_configure("partial", foreground="#78c7ff")
        self.text.tag_configure("uncertain", foreground="#f8c471")
        self.text.tag_configure("callsign", foreground="#7cfc98", font=("DejaVu Sans Mono", mono_size, "bold"))
        self.text.tag_configure("qcode", foreground="#d18cff", font=("DejaVu Sans Mono", mono_size, "bold"))
        self.text.tag_configure("procedure", foreground="#ffd166")
        self.text.tag_configure("report", foreground="#ff9f5a", font=("DejaVu Sans Mono", mono_size, "bold"))
        self.text.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")

        ttk.Label(self.frame, textvariable=self.context_status, wraplength=620, justify=tk.LEFT, font=("TkDefaultFont", 8)).grid(
            row=2, column=0, sticky="ew", pady=(1, 0)
        )

    def handle_decoder_event(self, event: dict) -> str | None:
        kind = event.get("kind")
        if kind in {"partial", "revise", "final"}:
            seg = event.get("seg")
            if seg is not None:
                try:
                    seg_int = int(seg)
                except (TypeError, ValueError):
                    return None
                previous = self.segments.get(seg_int, {})
                entry = {
                    "text": str(event.get("text", "")),
                    "final": kind == "final",
                    "start_s": event.get("start_s", previous.get("start_s")),
                    "end_s": event.get("end_s", previous.get("end_s")),
                    "token_kind": previous.get("token_kind"),
                    "token_text": previous.get("token_text"),
                    "confidence": self.stream_confidence,
                    "wpm": self.stream_wpm,
                }
                self.segments[seg_int] = entry
                if len(self.segments) > 2500:
                    for old in sorted(self.segments)[:-2500]:
                        del self.segments[old]
                self.redraw_decoded_text()
                self.decode_status.set("Zeichen finalisiert" if kind == "final" else "live")
        elif kind == "meta":
            carrier = event.get("carrier_hz")
            wpm = event.get("wpm")
            snr = event.get("snr_db")
            status = event.get("status", "?")
            self.stream_confidence = status
            self.stream_wpm = wpm
            self.meta_status.set(
                "Ton: {} Hz   Speed: {} WPM   SNR: {} dB".format(
                    "—" if carrier is None else f"{carrier:.1f}",
                    "—" if wpm is None else f"{wpm:.1f}",
                    "—" if snr is None else f"{snr:.1f}",
                )
            )
            self.decode_status.set(str(status))
        elif kind == "code":
            return self.handle_code_token(event.get("token", {}))
        return None

    def classify_token(self, token: dict) -> tuple[str, str]:
        kind = str(token.get("kind", ""))
        if kind == "callsign":
            return "callsign", "Rufzeichen"
        if kind.startswith("q"):
            return "qcode", "Q-Code"
        if kind in {"procedure", "abbreviation"}:
            return "procedure", "Abkürzung/Prozedur"
        if kind in {"report", "number", "contest"} or token.get("pack") == "contest":
            return "report", "Rapport/Nummer"
        return "procedure", kind or "Code"

    def handle_code_token(self, token: dict) -> str | None:
        if not token:
            return None
        tag, label = self.classify_token(token)
        token = dict(token)
        token["ui_tag"] = tag
        token["ui_label"] = label
        marked = self.mark_token_range(token, tag)
        key = (token.get("text"), token.get("start_s"), token.get("end_s"), token.get("kind"))
        if key not in [(item.get("text"), item.get("start_s"), item.get("end_s"), item.get("kind")) for item in self.context_tokens]:
            self.context_tokens.append(token)
            self.context_tokens = self.context_tokens[-24:]
        self.update_context_status()
        if marked:
            self.redraw_decoded_text()
        text = token.get("text", "")
        meaning = token.get("meaning", "")
        return f"{label}: {text} — {meaning}".strip(" —")

    def mark_token_range(self, token: dict, tag: str) -> bool:
        try:
            start = float(token.get("start_s"))
            end = float(token.get("end_s"))
        except (TypeError, ValueError):
            return False
        marked = False
        token_text = str(token.get("text", ""))
        for entry in self.segments.values():
            try:
                seg_start = float(entry.get("start_s"))
                seg_end = float(entry.get("end_s"))
            except (TypeError, ValueError):
                continue
            overlap = min(seg_end, end) - max(seg_start, start)
            center = (seg_start + seg_end) / 2.0
            if overlap > 0.004 or (start <= center <= end):
                entry["token_kind"] = tag
                entry["token_text"] = token_text
                marked = True
        return marked

    def update_context_status(self) -> None:
        if not self.context_tokens:
            self.context_status.set("Kontext: noch keine Rufzeichen/Q-Codes erkannt")
            return
        parts = []
        for token in self.context_tokens[-3:]:
            text = str(token.get("text", ""))
            label = str(token.get("ui_label", "Code"))
            meaning = str(token.get("meaning", ""))
            value = token.get("value")
            detail = meaning
            if value:
                detail = f"{meaning} [{value}]" if meaning else str(value)
            parts.append(f"{text}: {label}" + (f" — {detail}" if detail else ""))
        self.context_status.set("Kontext: " + "  |  ".join(parts))

    def redraw_decoded_text(self) -> None:
        self.text.configure(state=tk.NORMAL)
        self.text.delete("1.0", tk.END)
        joined = "".join(str(entry.get("text", "")) for entry in self.segments.values())
        nonspace = [ch for ch in joined if not ch.isspace()]
        star_ratio = (sum(ch == "*" for ch in nonspace) / len(nonspace)) if nonspace else 0.0
        stream_suspicious = len(nonspace) >= 40 and star_ratio > 0.08
        for seg in sorted(self.segments):
            entry = self.segments[seg]
            value = entry.get("text", "")
            wpm = entry.get("wpm")
            speed_suspicious = False
            if self.suspicious_wpm > 0 and wpm is not None:
                try:
                    speed_suspicious = float(wpm) > self.suspicious_wpm
                except (TypeError, ValueError):
                    speed_suspicious = False
            uncertain = stream_suspicious or speed_suspicious or entry.get("confidence") in {"low_confidence", "no_signal"}
            if uncertain:
                tag = "uncertain"
            elif entry.get("token_kind"):
                tag = entry["token_kind"]
            elif entry.get("final"):
                tag = "final"
            else:
                tag = "partial"
            if tag == "uncertain" and self.hide_uncertain.get():
                continue
            self.text.insert(tk.END, value, tag)
        self.text.insert(tk.END, "\n")
        self.text.see(tk.END)
        self.text.configure(state=tk.DISABLED)


class LiveGui:
    def __init__(self, pipeline: CWPipeline, shutdown_event=None, suspicious_wpm: float = 45.0):
        self.pipeline = pipeline
        self.shutdown_event = shutdown_event
        self.suspicious_wpm = suspicious_wpm
        self.root = tk.Tk()
        self.root.title("CW Live")
        self.decoder_specs = pipeline.decoder_specs or [{"id": "auto", "label": "Auto"}]
        dual = len(self.decoder_specs) > 1
        self.root.geometry("740x830" if dual else "700x650")
        self.root.minsize(560, 620 if dual else 480)
        self.topmost = tk.BooleanVar(value=True)
        self.hide_uncertain = tk.BooleanVar(value=False)
        self.root.attributes("-topmost", True)
        self._configure_dark_theme()

        self.last_level = None
        self.peak_hold_db = -math.inf
        self.last_status = "bereit"
        self.record_status = tk.StringVar(value="Aufnahme: startet …")
        self.file_status = tk.StringVar(value="Datei: —")
        self.clock_utc = tk.StringVar(value="—")
        self.clock_local = tk.StringVar(value="—")
        self.clock_date = tk.StringVar(value="—")
        self.battery_status = tk.StringVar(value="Akku: —")
        self.level_status = tk.StringVar(value="Pegel: —")
        self.warn_status = tk.StringVar(value="")
        self.gain_status = tk.StringVar(value="Gain: —")
        self.views: dict[str, DecoderView] = {}
        self._closing = False
        self.sdr_rec_proc = None
        self.sdr_rec_path = None
        self.sdr_auto_target: int | None = None  # epoch-sekunden des auto-rec
        self.qrg_mhz: float | None = None
        self.dx_hit = None          # letzter unbestaetigter dx-watch-Treffer
        self.dx_seen_id = None      # bereits gezeigte Treffer-IDs
        self.dx_blink = False       # blink-phase
        self.dx_state_path = pipeline.config.log_dir / "dx-watch-state.json"

        self._build()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(80, self.poll_events)
        self.root.after(500, self.update_recording_stats)
        self._update_clock()
        self._update_gain_label()
        self._restore_gui_state()
        self._tick_sdr_auto()

    def _refit_height(self) -> None:
        """Nach dem Ein-/Ausklappen die Fensterhoehe an den Inhalt anpassen."""
        self.root.update_idletasks()
        self.root.geometry(f"{self.root.winfo_width()}x{self.root.winfo_reqheight()}")

    def _update_clock(self) -> None:
        """UTC + Anzeige-Zone (CW_CLOCK_TZ, sonst System) gross, Datum klein — 24-h."""
        import os
        from datetime import datetime, timezone
        if not hasattr(self, "_clock_tz"):
            self._clock_tz = datetime.now().astimezone().tzinfo  # fallback: system
            zone = os.environ.get("CW_CLOCK_TZ", "")
            if zone:
                try:
                    from zoneinfo import ZoneInfo
                    self._clock_tz = ZoneInfo(zone)
                except Exception:
                    pass
        now = datetime.now(self._clock_tz)
        utc = datetime.now(timezone.utc)
        self.clock_utc.set(utc.strftime("%H:%M:%S") + " UTC")
        self.clock_local.set(now.strftime("%H:%M:%S") + " " + (now.tzname() or "lokal"))
        self.clock_date.set(utc.strftime("UTC: %d.%m.%Y") + "   ·   lokal: " + now.strftime("%d.%m.%Y"))
        if self.root.winfo_exists():
            self.root.after(1000, self._update_clock)

    def _configure_dark_theme(self) -> None:
        bg = "#101317"
        panel = "#171c22"
        field = "#20262e"
        fg = "#eeeeee"
        muted = "#b5bcc5"
        border = "#38414c"
        self.root.configure(bg=bg)
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", background=bg, foreground=fg, fieldbackground=field, bordercolor=border, darkcolor=bg, lightcolor=bg)
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("TLabelframe", background=bg, foreground=fg, bordercolor=border)
        style.configure("TLabelframe.Label", background=bg, foreground=fg)
        style.configure("TButton", background=field, foreground=fg, bordercolor=border, focusthickness=1, focuscolor=border, padding=(6, 3))
        style.map(
            "TButton",
            background=[("active", "#2b333d"), ("pressed", "#35404c"), ("disabled", panel)],
            foreground=[("disabled", "#777f89")],
        )
        style.configure("TCheckbutton", background=bg, foreground=fg)
        style.map(
            "TCheckbutton",
            background=[("active", bg)],
            foreground=[("disabled", "#777f89")],
        )
        style.configure("TScrollbar", background=field, troughcolor=panel, bordercolor=border, arrowcolor=fg)
        style.map("TScrollbar", background=[("active", "#3a4652")])
        style.configure("Muted.TLabel", background=bg, foreground=muted)

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=8)
        outer.pack(fill=tk.BOTH, expand=True)
        outer.columnconfigure(0, weight=1)

        top = ttk.Frame(outer)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        top.columnconfigure(2, weight=1)
        ttk.Label(top, textvariable=self.record_status, font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, sticky="w")
        clock = ttk.Frame(top)
        clock.grid(row=0, column=1)
        clock_line = ttk.Frame(clock)
        clock_line.grid(row=0, column=0)
        ttk.Label(clock_line, textvariable=self.clock_utc, font=("TkDefaultFont", 13, "bold")).grid(row=0, column=0, padx=(0, 12))
        ttk.Label(clock_line, textvariable=self.clock_local, font=("TkDefaultFont", 13, "bold"), style="Muted.TLabel").grid(row=0, column=1)
        ttk.Label(clock, textvariable=self.clock_date, font=("TkDefaultFont", 8), style="Muted.TLabel").grid(row=1, column=0)
        self.battery_label = ttk.Label(clock, textvariable=self.battery_status, font=("DejaVu Sans Mono", 8), style="Muted.TLabel")
        self.battery_label.grid(row=2, column=0)
        ttk.Label(top, textvariable=self.file_status).grid(row=0, column=2, sticky="e")

        meter_sec = Collapsible(outer, "Eingangspegel", on_toggle=self._refit_height)
        meter_sec.grid(row=1, column=0, sticky="ew", pady=(7, 4))
        meter_frame = meter_sec.body
        self.meter = tk.Canvas(meter_frame, height=54, highlightthickness=0, bg="#171a1f")
        self.meter.grid(row=0, column=0, columnspan=4, sticky="ew", padx=6, pady=(4, 0))
        self.meter.bind("<Configure>", lambda _event: self.draw_meter())
        ttk.Label(meter_frame, textvariable=self.level_status).grid(row=1, column=0, sticky="w", padx=6)
        self.warn_label = ttk.Label(meter_frame, textvariable=self.warn_status, font=("TkDefaultFont", 10, "bold"))
        self.warn_label.grid(row=1, column=1, sticky="e", padx=4)
        ttk.Button(meter_frame, text="Gain −", width=8, command=lambda: self.change_gain(-1)).grid(row=1, column=2, padx=(4, 2), pady=3)
        ttk.Button(meter_frame, text="Gain +", width=8, command=lambda: self.change_gain(1)).grid(row=1, column=3, padx=(2, 6), pady=3)
        ttk.Label(meter_frame, textvariable=self.gain_status).grid(row=2, column=0, columnspan=4, sticky="w", padx=6, pady=(0, 4))

        legend = ttk.Frame(outer)
        legend.grid(row=2, column=0, sticky="w")
        for column, (label, color) in enumerate(
            [
                ("Rufzeichen", "#7cfc98"),
                ("Q-Code", "#d18cff"),
                ("Abkürzung/Prozedur", "#ffd166"),
                ("Rapport/Nummer", "#ff9f5a"),
                ("live", "#78c7ff"),
                ("unsicher", "#f8c471"),
            ]
        ):
            ttk.Label(legend, text="■ " + label, foreground=color, font=("TkDefaultFont", 8)).grid(row=0, column=column, padx=(0, 8))
        ttk.Checkbutton(legend, text="unsichere ausblenden", variable=self.hide_uncertain, command=self.redraw_all_decoders).grid(
            row=0, column=6, padx=(5, 0)
        )

        op_sec = Collapsible(outer, "Betrieb: QRG + SDR-Monitor", on_toggle=self._refit_height)
        op_sec.grid(row=3, column=0, sticky="ew", pady=(3, 0))
        op_frame = op_sec.body
        op_frame.columnconfigure(6, weight=1)
        ttk.Label(op_frame, text="QRG (MHz):").grid(row=0, column=0, padx=(6, 2), pady=3)
        self.qrg_entry = ttk.Entry(op_frame, width=11)
        self.qrg_entry.grid(row=0, column=1, padx=(0, 4))
        self.qrg_entry.bind("<Return>", lambda _e: self.apply_qrg())
        ttk.Button(op_frame, text="setzen", width=7, command=self.apply_qrg).grid(row=0, column=2, padx=(0, 8))
        self.qrg_status = tk.StringVar(value="—")
        ttk.Label(op_frame, textvariable=self.qrg_status, style="Muted.TLabel").grid(row=0, column=3, sticky="w")
        self.sdr_rec_btn = ttk.Button(op_frame, text="● REC", width=8, command=self.toggle_sdr_rec)
        self.sdr_rec_btn.grid(row=0, column=4, padx=(14, 4))
        self.sdr_rec_status = tk.StringVar(value="SDR-Monitor: aus")
        ttk.Label(op_frame, textvariable=self.sdr_rec_status, style="Muted.TLabel").grid(row=0, column=5, sticky="w")
        self.dx_btn = tk.Button(op_frame, text="DX", width=20, command=self.dx_ack,
                                bg="#2b2b2b", fg="#888888", activebackground="#3a3a3a",
                                relief="ridge", bd=1)
        self.dx_btn.grid(row=0, column=6, padx=6, pady=3, sticky="ew")
        ttk.Button(op_frame, text="⊙ jetzt", width=8, command=self.qrg_now_hint).grid(row=0, column=7, padx=6, pady=3, sticky="e")
        ttk.Label(op_frame, text="Auto-REC ab (UTC):").grid(row=1, column=0, columnspan=2, padx=(6, 2), sticky="e")
        self.sdr_auto_entry = ttk.Entry(op_frame, width=7)
        self.sdr_auto_entry.grid(row=1, column=2, padx=(0, 4))
        self.sdr_auto_btn = ttk.Button(op_frame, text="armen", width=7, command=self.arm_sdr_auto)
        self.sdr_auto_btn.grid(row=1, column=3, padx=(0, 8), sticky="w")
        self.sdr_auto_status = tk.StringVar(value="")
        ttk.Label(op_frame, textvariable=self.sdr_auto_status, style="Muted.TLabel").grid(row=1, column=4, columnspan=4, sticky="w")

        dec_sec = Collapsible(outer, "Decoder: CW-Text", on_toggle=self._refit_height)
        dec_sec.grid(row=4, column=0, sticky="nsew", pady=(5, 3))
        decoder_container = dec_sec.body
        decoder_container.columnconfigure(0, weight=1)
        outer.rowconfigure(4, weight=1)
        compact = len(self.decoder_specs) > 1
        for row, spec in enumerate(self.decoder_specs):
            view = DecoderView(
                decoder_container,
                str(spec.get("id", "auto")),
                str(spec.get("label", spec.get("id", "Auto"))),
                row,
                self.hide_uncertain,
                compact,
                self.suspicious_wpm,
            )
            self.views[view.decoder_id] = view

        scan_sec = Collapsible(outer, "Bandscan: alle Stationen im NF-Band (verzögerte Nachanalyse)", on_toggle=self._refit_height)
        scan_sec.grid(row=5, column=0, sticky="ew", pady=(0, 3))
        scan_frame = scan_sec.body
        scan_header = ttk.Frame(scan_frame)
        scan_header.grid(row=0, column=0, sticky="ew")
        scan_header.columnconfigure(0, weight=1)
        self.scan_status = tk.StringVar(value="wartet auf erste Analyse …")
        self.scan_meta = tk.StringVar(value="")
        ttk.Label(scan_header, textvariable=self.scan_status, font=("TkDefaultFont", 9, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(scan_header, textvariable=self.scan_meta, font=("TkDefaultFont", 8)).grid(row=0, column=1, sticky="e")
        scan_text_frame = ttk.Frame(scan_frame)
        scan_text_frame.grid(row=1, column=0, sticky="ew", pady=(3, 1))
        scan_text_frame.columnconfigure(0, weight=1)
        self.scan_text = tk.Text(
            scan_text_frame,
            height=6,
            wrap="none",
            font=("DejaVu Sans Mono", 10),
            bg="#101418",
            fg="#eeeeee",
            insertbackground="#eeeeee",
            relief=tk.FLAT,
            padx=8,
            pady=4,
        )
        scan_scroll = ttk.Scrollbar(scan_text_frame, orient=tk.VERTICAL, command=self.scan_text.yview)
        self.scan_text.configure(yscrollcommand=scan_scroll.set, state=tk.DISABLED)
        self.scan_text.tag_configure("freq", foreground="#78c7ff", font=("DejaVu Sans Mono", 10, "bold"))
        self.scan_text.tag_configure("snr_strong", foreground="#7cfc98")
        self.scan_text.tag_configure("snr_mid", foreground="#ffd166")
        self.scan_text.tag_configure("snr_weak", foreground="#ff9f5a")
        self.scan_text.tag_configure("station_text", foreground="#f0f0f0")
        self.scan_text.tag_configure("empty", foreground="#777777")
        self.scan_text.grid(row=0, column=0, sticky="ew")
        scan_scroll.grid(row=0, column=1, sticky="ns")
        if not self.pipeline.config.bandscan:
            scan_sec.grid_remove()

        ft8_sec = Collapsible(outer, "FT8: slotweise Dekodierung (15 s, wanduhrgenau)", on_toggle=self._refit_height)
        ft8_sec.grid(row=6, column=0, sticky="ew", pady=(0, 3))
        ft8_frame = ft8_sec.body
        ft8_header = ttk.Frame(ft8_frame)
        ft8_header.grid(row=0, column=0, sticky="ew")
        ft8_header.columnconfigure(0, weight=1)
        self.ft8_status = tk.StringVar(value="wartet auf ersten vollen Slot …")
        self.ft8_meta = tk.StringVar(value="")
        ttk.Label(ft8_header, textvariable=self.ft8_status, font=("TkDefaultFont", 9, "bold")).grid(row=0, column=0, sticky="w")
        ttk.Label(ft8_header, textvariable=self.ft8_meta, font=("TkDefaultFont", 8)).grid(row=0, column=1, sticky="e")
        ft8_text_frame = ttk.Frame(ft8_frame)
        ft8_text_frame.grid(row=1, column=0, sticky="ew", pady=(3, 1))
        ft8_text_frame.columnconfigure(0, weight=1)
        self.ft8_text = tk.Text(
            ft8_text_frame,
            height=6,
            wrap="none",
            font=("DejaVu Sans Mono", 10),
            bg="#101418",
            fg="#eeeeee",
            insertbackground="#eeeeee",
            relief=tk.FLAT,
            padx=8,
            pady=4,
        )
        ft8_scroll = ttk.Scrollbar(ft8_text_frame, orient=tk.VERTICAL, command=self.ft8_text.yview)
        self.ft8_text.configure(yscrollcommand=ft8_scroll.set, state=tk.DISABLED)
        self.ft8_text.tag_configure("slot_time", foreground="#777777")
        self.ft8_text.tag_configure("snr_strong", foreground="#7cfc98")
        self.ft8_text.tag_configure("snr_mid", foreground="#ffd166")
        self.ft8_text.tag_configure("snr_weak", foreground="#ff9f5a")
        self.ft8_text.tag_configure("msg", foreground="#f0f0f0")
        self.ft8_text.tag_configure("geo", foreground="#57d0e0")
        self.ft8_text.tag_configure("empty", foreground="#777777")
        self.ft8_text.grid(row=0, column=0, sticky="ew")
        ft8_scroll.grid(row=0, column=1, sticky="ns")
        if not self.pipeline.config.ft8:
            ft8_sec.grid_remove()

        bottom = ttk.Frame(outer)
        bottom.grid(row=7, column=0, sticky="ew", pady=(4, 0))
        bottom.columnconfigure(0, weight=1)
        self.bottom_status = ttk.Label(bottom, text="bereit")
        self.bottom_status.grid(row=0, column=0, sticky="w")
        ttk.Checkbutton(bottom, text="immer oben", variable=self.topmost, command=self.update_topmost).grid(row=0, column=1, padx=6)
        ttk.Button(bottom, text="Stopp", command=self.close).grid(row=0, column=2, sticky="e")

    def handle_bandscan_event(self, event: dict) -> None:
        channels = event.get("channels", [])
        wall = str(event.get("wall_time", ""))[11:19]
        window_s = event.get("window_s", 0)
        scan_ms = event.get("scan_ms", 0)
        self.scan_meta.set(f"Scan {wall} · Fenster {window_s:.0f} s · {scan_ms:.0f} ms")
        self.scan_status.set(f"{len(channels)} Signalquelle(n) im Band" if channels else "keine getasteten Signale erkannt")
        self.scan_text.configure(state=tk.NORMAL)
        self.scan_text.delete("1.0", tk.END)
        if not channels:
            self.scan_text.insert(tk.END, "keine Stationen im Analysefenster erkannt\n", "empty")
        for ch in channels:
            freq = float(ch.get("freq_hz", 0.0))
            snr = float(ch.get("snr_db", 0.0))
            text = str(ch.get("text", "")).strip()
            self.scan_text.insert(tk.END, f"{freq:7.1f} Hz", "freq")
            snr_tag = "snr_strong" if snr >= 20 else "snr_mid" if snr >= 12 else "snr_weak"
            self.scan_text.insert(tk.END, f"  {snr:5.1f} dB  ", snr_tag)
            self.scan_text.insert(tk.END, (text if text else "—") + "\n", "station_text")
        self.scan_text.configure(state=tk.DISABLED)

    def handle_battery_event(self, event: dict) -> None:
        """Akkustand in der Kopfzeile: Balken + Prozent + Ladesymbol."""
        pct = event.get("percent")
        if pct is None:
            return
        pct = int(pct)
        filled = max(0, min(5, round(pct / 20)))
        bar = "▮" * filled + "▯" * (5 - filled)
        symbol = {
            "Charging": "⚡",
            "Discharging": "▼",
            "Full": "✓",
            "Not charging": "■",
        }.get(str(event.get("status", "")), "?")
        self.battery_status.set(f"Akku {bar} {pct}% {symbol} {event.get('status', '')}")
        self.battery_label.configure(foreground="#ff9f5a" if pct <= 20 else "#b5bcc5")

    def handle_ft8_event(self, event: dict) -> None:
        messages = event.get("messages", [])
        slot = str(event.get("slot_start", ""))[11:19]
        decode_ms = event.get("decode_ms", 0)
        total = event.get("decoded_total", 0)
        slots = event.get("slots_total", 0)
        self.ft8_status.set(f"Slot {slot}: {len(messages)} Telegramm(e)" if messages else f"Slot {slot}: keine Dekodierung")
        self.ft8_meta.set(f"{decode_ms:.0f} ms · {slots} Slots · {total} gesamt")
        self.ft8_text.configure(state=tk.NORMAL)
        if not messages and slots <= 1:
            self.ft8_text.insert(tk.END, f"{slot}  nichts dekodiert\n", "empty")
        for msg in messages:
            snr = float(msg.get("snr_db", 0.0))
            snr_tag = "snr_strong" if snr >= 0 else "snr_mid" if snr >= -12 else "snr_weak"
            self.ft8_text.insert(tk.END, f"{slot}  ", "slot_time")
            self.ft8_text.insert(tk.END, f"{snr:+5.1f} dB", snr_tag)
            self.ft8_text.insert(tk.END, f"  dt {float(msg.get('dt_s', 0.0)):+.2f}  {int(msg.get('freq_hz', 0)):4d} Hz  ", "slot_time")
            text = str(msg.get("text", ""))
            stations = msg.get("stations", [])
            pos = 0
            for st in stations:
                idx = text.upper().find(st["call"], pos)
                if idx < 0:
                    continue
                end = idx + len(st["call"])
                self.ft8_text.insert(tk.END, text[pos:end], "msg")
                badge = st.get("iso2") or "?"
                if st.get("dist_km") is not None:
                    badge += f" {st['dist_km']} km"
                self.ft8_text.insert(tk.END, f"[{badge}]", "geo")
                pos = end
            self.ft8_text.insert(tk.END, text[pos:] + "\n", "msg")
        # puffertiefe begrenzen: aelteste zeilen entfernen
        line_count = int(self.ft8_text.index("end-1c").split(".")[0])
        if line_count > 400:
            self.ft8_text.delete("1.0", f"{line_count - 400}.0")
        self.ft8_text.see(tk.END)
        self.ft8_text.configure(state=tk.DISABLED)

    def update_topmost(self) -> None:
        self.root.attributes("-topmost", bool(self.topmost.get()))

    def redraw_all_decoders(self) -> None:
        for view in self.views.values():
            view.redraw_decoded_text()

    def apply_qrg(self) -> None:
        """Manuell eingetragene Empfangsfrequenz ins Event-Log schreiben
        (Ersatz fuer CAT bis das Kabel da ist)."""
        raw = self.qrg_entry.get().strip().replace(",", ".")
        try:
            mhz = float(raw)
        except ValueError:
            self.qrg_status.set(f"ungueltig: {raw!r}")
            return
        if not (0.03 <= mhz <= 3000):
            self.qrg_status.set(f"ausserhalb Bereich: {mhz} MHz")
            return
        self.qrg_mhz = mhz
        self.qrg_status.set(f"{mhz:.4f} MHz — geloggt")
        self.pipeline.log_event("qrg", freq_hz=round(mhz * 1e6), source="manual")
        self._save_gui_state()
        self._tune_kiwisdr(mhz)

    def _tune_kiwisdr(self, mhz: float) -> None:
        """Browser-SDR auf die neue QRG abstimmen — KiwiSDR/OpenWebRX nehmen
        die Frequenz als URL-Parameter entgegen (Basis-URL via CW_KIWISDR_URL
        in .env; ohne Eintrag passiert nichts). Mode: LSB unter 10 MHz."""
        import os
        import subprocess
        base = os.environ.get("CW_KIWISDR_URL", "").strip().rstrip("/")
        if not base:
            return
        mode = "lsb" if mhz < 10 else "usb"
        url = f"{base}/?f={mhz * 1000:.2f}{mode}"
        try:
            subprocess.Popen(["xdg-open", url],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except FileNotFoundError:
            pass

    def qrg_now_hint(self) -> None:
        """Hinweis, was gemeint ist — Feld bewusst leer lassen wenn unbekannt."""
        self.qrg_status.set("z.B. 7.074 oder 14.074 — <Enter> speichert ins Log")

    def toggle_sdr_rec(self) -> None:
        """SDR-Monitor-Aufnahme (Lautsprecher-Ausgang = Browser-SDR-Audio) start/stop."""
        if self.sdr_rec_proc is not None and self.sdr_rec_proc.poll() is None:
            self.sdr_rec_proc.send_signal(__import__("signal").SIGINT)
            try:
                self.sdr_rec_proc.wait(timeout=5)
            except Exception:
                self.sdr_rec_proc.kill()
            self.sdr_rec_proc = None
            self.sdr_rec_btn.configure(text="● REC")
            self.sdr_rec_status.set("SDR-Monitor: aus")
            self.pipeline.log_event("sdr_monitor_stop", path=str(self.sdr_rec_path or ""))
            self.sdr_rec_path = None
            return
        import subprocess
        from datetime import datetime
        try:
            sink = subprocess.run(
                ["pactl", "get-default-sink"], capture_output=True, text=True, timeout=5,
            ).stdout.strip()
        except Exception:
            sink = ""
        if not sink:
            sink = "alsa_output.pci-0000_00_1f.3-platform-skl_hda_dsp_generic.HiFi__Speaker__sink"
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        path = self.pipeline.config.output_dir / f"sdr-monitor-{stamp}.wav"
        cmd = ["pw-record", "--target", sink, "--raw", "--format", "s16",
               "--rate", "48000", "--channels", "1", str(path)]
        try:
            self.sdr_rec_proc = subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except FileNotFoundError:
            self.sdr_rec_status.set("pw-record fehlt!")
            return
        self.sdr_rec_path = path
        self.sdr_rec_btn.configure(text="■ STOP")
        self.sdr_rec_status.set(f"REC → {path.name}")
        self.pipeline.log_event("sdr_monitor_start", path=str(path), sink=sink)

    def arm_sdr_auto(self) -> None:
        """Auto-Start der SDR-Monitor-Aufnahme zu einer UTC-Uhrzeit (HH:MM)
        scharf schalten; einmalige Ausloesung, danach wieder unarmed."""
        raw = self.sdr_auto_entry.get().strip()
        if not raw:
            self.sdr_auto_target = None
            self.sdr_auto_status.set("Auto-REC: aus")
            self._save_gui_state()
            return
        import re
        from datetime import datetime, timezone
        m = re.fullmatch(r"(\d{1,2})[:.]?(\d{2})", raw)
        if not m:
            self.sdr_auto_status.set(f"ungueltig: {raw!r} (Format HH:MM)")
            return
        hh, mm = int(m.group(1)), int(m.group(2))
        now = datetime.now(timezone.utc)
        target = now.replace(hour=hh % 24, minute=mm % 60, second=0, microsecond=0)
        if target.timestamp() <= now.timestamp():
            from datetime import timedelta
            target += timedelta(days=1)
        self.sdr_auto_target = int(target.timestamp())
        self.sdr_auto_status.set(f"gearmt: REC ab {hh:02d}:{mm:02d} UTC")
        self._save_gui_state()

    def _tick_sdr_auto(self) -> None:
        """1-s-Tick: loest die gearte SDR-Monitor-Aufnahme aus, pollt den
        dx-watch-State und laesst den DX-Button bei neuem Spot blinken."""
        if self.sdr_auto_target is not None:
            import time as _t
            if _t.time() >= self.sdr_auto_target:
                self.sdr_auto_target = None
                self.sdr_auto_status.set("")
                if self.sdr_rec_proc is None or self.sdr_rec_proc.poll() is not None:
                    self.toggle_sdr_rec()
                    self.sdr_rec_status.set(self.sdr_rec_status.get() + " [auto]")
        try:
            if self.dx_state_path.exists():
                import json as _json
                hit = _json.loads(self.dx_state_path.read_text())
                if hit.get("hit_id") != self.dx_seen_id:
                    self.dx_seen_id = hit.get("hit_id")
                    self.dx_hit = hit
        except Exception:
            pass
        self.dx_blink = not self.dx_blink
        if self.dx_hit is not None:
            if self.dx_blink:
                self.dx_btn.configure(
                    text=f"DX! {self.dx_hit.get('call','')} {self.dx_hit.get('freq_mhz','')} MHz",
                    bg="#cc5500", fg="#ffffff", activebackground="#cc5500")
            else:
                self.dx_btn.configure(
                    text=f"DX! {self.dx_hit.get('call','')} {self.dx_hit.get('freq_mhz','')} MHz",
                    bg="#2b2b2b", fg="#ffaa66", activebackground="#3a3a3a")
        if self.root.winfo_exists():
            self.root.after(1000, self._tick_sdr_auto)

    def dx_ack(self) -> None:
        """Blinkenden DX-Button quittieren: uebernimmt die gespottete QRG ins
        Eingabefeld und loggt sie sofort (ein Klick = QRG ist gesetzt)."""
        if self.dx_hit is None:
            return
        mhz = self.dx_hit.get("freq_mhz")
        if mhz:
            self.qrg_entry.delete(0, tk.END)
            self.qrg_entry.insert(0, f"{mhz:.4f}")
            self.apply_qrg()
        call = self.dx_hit.get("call", "")
        band = self.dx_hit.get("band", "")
        spotter = self.dx_hit.get("spotter", "")
        self.pipeline.log_event(
            "dx_spot_ack", call=call, freq_mhz=mhz, band=band, spotter=spotter)
        self.dx_hit = None
        self.dx_btn.configure(text="DX", bg="#2b2b2b", fg="#888888",
                              activebackground="#3a3a3a")
        self.qrg_status.set(f"{call} via {spotter} uebernommen")

    def _save_gui_state(self) -> None:
        """QRG + Auto-REC-Zeit persistieren — ueberlebt cw-live-Neustarts."""
        try:
            import json as _json
            state = {
                "qrg_mhz": self.qrg_mhz,
                "sdr_auto_raw": self.sdr_auto_entry.get() if hasattr(self, "sdr_auto_entry") else "",
                "sdr_auto_target": self.sdr_auto_target,
            }
            (self.pipeline.config.log_dir / "gui-state.json").write_text(
                _json.dumps(state))
        except Exception:
            pass

    def _restore_gui_state(self) -> None:
        """Persistierte Feldwerte nach dem Bau wieder einsetzen."""
        try:
            import json as _json
            state = _json.loads(
                (self.pipeline.config.log_dir / "gui-state.json").read_text())
        except Exception:
            return
        if state.get("qrg_mhz"):
            self.qrg_mhz = state["qrg_mhz"]
            self.qrg_entry.delete(0, tk.END)
            self.qrg_entry.insert(0, f"{state['qrg_mhz']:.4f}")
            self.qrg_status.set(f"{state['qrg_mhz']:.4f} MHz — restauriert")
        if state.get("sdr_auto_raw"):
            self.sdr_auto_entry.delete(0, tk.END)
            self.sdr_auto_entry.insert(0, state["sdr_auto_raw"])
        target = state.get("sdr_auto_target")
        if target:
            import time as _t
            from datetime import datetime, timezone
            if target > _t.time():
                self.sdr_auto_target = int(target)
                ts = datetime.fromtimestamp(target, timezone.utc)
                self.sdr_auto_status.set(
                    f"gearmt (restauriert): REC ab {ts:%H:%M} UTC")

    def change_gain(self, delta: int) -> None:
        try:
            value = self.pipeline.adjust_gain(delta)
            self.last_status = f"Capture-Gain auf {value} gesetzt"
        except (AlsaError, Exception) as exc:
            self.last_status = f"Gain nicht änderbar: {exc}"
        self.bottom_status.configure(text=self.last_status)
        self._update_gain_label()

    def _update_gain_label(self) -> None:
        status = self.pipeline.gain_status()
        if not status:
            self.gain_status.set("Gain: ALSA-Control nicht gefunden (alsamixer -c <Digirig> nutzen)")
            return
        agc = "unbekannt" if status.get("agc") is None else ("ein" if status.get("agc") else "aus")
        self.gain_status.set(
            f"Gain: {status.get('value')}/{status.get('maximum')}   AGC: {agc}   ALSA-Karte: {status.get('card')}"
        )

    def poll_events(self) -> None:
        if self.shutdown_event is not None and self.shutdown_event.is_set():
            self.close()
            return
        try:
            while True:
                item = self.pipeline.events.get_nowait()
                try:
                    self.handle_event(item)
                except Exception:
                    # ein einzelnes defektes event darf die anzeige nicht einfrieren
                    import traceback
                    traceback.print_exc()
        except queue.Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(80, self.poll_events)

    def handle_event(self, item: dict) -> None:
        kind = item.get("type")
        if kind == "level":
            self.last_level = item
            peak = item.get("peak_db", -math.inf)
            if peak > self.peak_hold_db:
                self.peak_hold_db = peak
            else:
                self.peak_hold_db = max(self.peak_hold_db - 0.15, peak)
            self.update_level_labels(item)
            self.draw_meter()
        elif kind == "decoder":
            event = item.get("event", {})
            decoder_id = str(event.get("decoder_id") or next(iter(self.views), "auto"))
            view = self.views.get(decoder_id)
            if view is not None:
                message = view.handle_decoder_event(event)
                if message:
                    self.bottom_status.configure(text=f"{view.label}: {message}")
        elif kind == "bandscan":
            self.handle_bandscan_event(item.get("event", {}))
        elif kind == "ft8":
            self.handle_ft8_event(item.get("event", {}))
        elif kind == "battery":
            self.handle_battery_event(item.get("event", {}))
        elif kind == "pipeline_started":
            self.record_status.set("Aufnahme: läuft")
            self.bottom_status.configure(text=f"Quelle: {item.get('source')}")
        elif kind == "process_exit":
            process = item.get("process")
            rc = item.get("returncode")
            if rc not in (0, None):
                self.warn_status.set(f"{process} endete mit Fehler {rc}")
            self.bottom_status.configure(text=f"{process} beendet (rc={rc})")
        elif kind in {"error", "warning"}:
            self.bottom_status.configure(text=item.get("message", "Fehler"))
            if kind == "error":
                self.warn_status.set("Fehler")
        elif kind == "process_stderr":
            line = item.get("line", "")
            if item.get("process") == "ffmpeg" or "error" in line.lower():
                self.bottom_status.configure(text=f"{item.get('process')}: {line[:110]}")
        elif kind == "gain":
            self._update_gain_label()
        elif kind == "capture_ended":
            self.record_status.set("Aufnahme: gestoppt/beendet")

    def update_level_labels(self, item: dict) -> None:
        rms = item.get("rms_db", -math.inf)
        peak = item.get("peak_db", -math.inf)
        clip_recent = item.get("clip_samples_recent", 0)
        clip_total = item.get("clip_samples_total", 0)
        self.level_status.set(
            f"RMS {format_db(rms)} dBFS   Peak {format_db(peak)} dBFS   Clips gesamt {clip_total}"
        )
        if clip_recent:
            self.warn_status.set("CLIP!")
        elif self.peak_hold_db >= -3.0:
            self.warn_status.set("ZU HOCH")
        elif self.peak_hold_db >= -12.0:
            self.warn_status.set("guter Bereich")
        else:
            self.warn_status.set("headroom")

    def draw_meter(self) -> None:
        canvas = self.meter
        width = max(canvas.winfo_width(), 120)
        height = max(canvas.winfo_height(), 54)
        canvas.delete("all")
        left = 8
        right = width - 8
        top = 12
        bottom = height - 18
        span = right - left

        def x_for(db: float) -> float:
            if math.isinf(db):
                return left
            return left + max(0.0, min(1.0, (db + 60.0) / 60.0)) * span

        zones = [
            (-60, -18, "#173d24"),
            (-18, -12, "#53651d"),
            (-12, -6, "#6c521b"),
            (-6, 0, "#64211e"),
        ]
        for start, end, color in zones:
            canvas.create_rectangle(x_for(start), top, x_for(end), bottom, fill=color, width=0)
        for db, label in [(-60, "-60"), (-40, "-40"), (-20, "-20"), (-12, "-12"), (-6, "-6"), (0, "0")]:
            x = x_for(db)
            canvas.create_line(x, bottom, x, bottom + 5, fill="#8a8f98")
            canvas.create_text(x, bottom + 12, text=label, fill="#aab0b8", font=("TkDefaultFont", 7))

        if self.last_level:
            rms = self.last_level.get("rms_db", -math.inf)
            peak = self.last_level.get("peak_db", -math.inf)
            if peak >= -3 or self.last_level.get("clip_samples_recent", 0):
                color = "#ff4d4d"
            elif peak >= -12:
                color = "#5ee67a"
            else:
                color = "#44b9e6"
            canvas.create_rectangle(left, top, x_for(rms), bottom, fill=color, width=0, stipple="gray50")
            canvas.create_rectangle(left, top, x_for(peak), bottom, outline=color, width=2)
            hold_x = x_for(self.peak_hold_db)
            canvas.create_line(hold_x, top - 4, hold_x, bottom + 2, fill="#ffcc66", width=2)

    def update_recording_stats(self) -> None:
        try:
            files = sorted(self.pipeline.config.output_dir.glob("cw-*.flac"))
            total = sum(path.stat().st_size for path in files if path.exists())
            latest = files[-1].name if files else "—"
            seconds = self.pipeline.bytes_captured / 2 / max(1, self.pipeline.config.rate)
            self.file_status.set(f"{latest}   {format_bytes(total)}   {len(files)} Seg.")
            running = self.pipeline.capture_proc is not None and self.pipeline.capture_proc.poll() is None
            if running:
                self.record_status.set(f"Aufnahme: läuft   {format_duration(seconds)}")
        except Exception:
            pass
        if self.root.winfo_exists():
            self.root.after(500, self.update_recording_stats)

    def close(self) -> None:
        if self._closing:
            return
        self._closing = True
        self.bottom_status.configure(text="stoppe und schreibe FLAC-Container fertig …")
        self.root.update_idletasks()
        if self.sdr_rec_proc is not None and self.sdr_rec_proc.poll() is None:
            self.sdr_rec_proc.send_signal(__import__("signal").SIGINT)
            try:
                self.sdr_rec_proc.wait(timeout=5)
            except Exception:
                self.sdr_rec_proc.kill()
        self.pipeline.stop()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def format_db(value: float) -> str:
    if math.isinf(value):
        return "-∞"
    return f"{value:.1f}"


def format_bytes(value: int) -> str:
    units = ["B", "KiB", "MiB", "GiB"]
    amount = float(value)
    for unit in units:
        if amount < 1024 or unit == units[-1]:
            return f"{amount:.1f} {unit}" if unit != "B" else f"{int(amount)} B"
        amount /= 1024
    return f"{value} B"


def format_duration(seconds: float) -> str:
    seconds = max(0, int(seconds))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"
