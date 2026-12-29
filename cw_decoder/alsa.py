import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


class AlsaError(RuntimeError):
    pass


@dataclass
class DigirigAlsaControl:
    card: int
    capture_numid: int | None = None
    capture_min: int = 0
    capture_max: int = 0
    agc_numid: int | None = None

    def _amixer(self, *args: str) -> str:
        cmd = ["amixer", "-c", str(self.card), *args]
        proc = subprocess.run(cmd, text=True, capture_output=True, timeout=5)
        if proc.returncode != 0:
            raise AlsaError((proc.stderr or proc.stdout).strip() or "amixer failed")
        return proc.stdout

    def get_capture(self) -> int | None:
        if self.capture_numid is None:
            return None
        out = self._amixer("cget", f"numid={self.capture_numid}")
        match = re.search(r": values=(\d+)", out)
        return int(match.group(1)) if match else None

    def set_capture(self, value: int) -> int:
        if self.capture_numid is None:
            raise AlsaError("Mic Capture Volume wurde nicht gefunden")
        value = max(self.capture_min, min(self.capture_max, int(value)))
        self._amixer("-q", "cset", f"numid={self.capture_numid}", str(value))
        return value

    def get_agc(self) -> bool | None:
        if self.agc_numid is None:
            return None
        out = self._amixer("cget", f"numid={self.agc_numid}")
        match = re.search(r": values=(on|off)", out)
        return None if match is None else match.group(1) == "on"

    def set_agc(self, enabled: bool) -> None:
        if self.agc_numid is None:
            raise AlsaError("Auto Gain Control wurde nicht gefunden")
        self._amixer("-q", "cset", f"numid={self.agc_numid}", "on" if enabled else "off")


def detect_usb_audio_card() -> int | None:
    path = Path("/proc/asound/cards")
    if not path.exists():
        return None
    lines = path.read_text(errors="replace").splitlines()
    best = None
    for index, line in enumerate(lines):
        match = re.match(r"\s*(\d+)\s+\[[^\]]+\]:\s*(.*)", line)
        if not match:
            continue
        description = match.group(2)
        if index + 1 < len(lines):
            description += " " + lines[index + 1]
        score = 0
        lower = description.lower()
        if "c-media" in lower:
            score += 10
        if "usb audio device" in lower:
            score += 5
        if "usb-audio" in lower:
            score += 3
        if score and (best is None or score > best[0]):
            best = (score, int(match.group(1)))
    return best[1] if best else None


def detect_digirig_control(card: int | None = None) -> DigirigAlsaControl | None:
    if card is None:
        card = detect_usb_audio_card()
    if card is None:
        return None

    proc = subprocess.run(
        ["amixer", "-c", str(card), "contents"],
        text=True,
        capture_output=True,
        timeout=5,
    )
    if proc.returncode != 0:
        return None

    control = DigirigAlsaControl(card=card)
    blocks = re.split(r"(?=^numid=)", proc.stdout, flags=re.MULTILINE)
    for block in blocks:
        header = block.splitlines()[0] if block.splitlines() else ""
        numid_match = re.search(r"numid=(\d+)", header)
        if not numid_match:
            continue
        numid = int(numid_match.group(1))
        if "name='Mic Capture Volume'" in header:
            control.capture_numid = numid
            limits = re.search(r"min=(\d+),max=(\d+)", block)
            if limits:
                control.capture_min = int(limits.group(1))
                control.capture_max = int(limits.group(2))
        elif "name='Auto Gain Control'" in header:
            control.agc_numid = numid
    return control if control.capture_numid is not None or control.agc_numid is not None else None
