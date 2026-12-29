import math
import time
from collections import deque

import numpy as np


class PCMLevelMeter:
    def __init__(self, sample_rate: int, hold_seconds: float = 2.0):
        self.sample_rate = sample_rate
        self.hold_seconds = hold_seconds
        self.total_samples = 0
        self.clipped_samples_total = 0
        self.max_peak_db = -math.inf
        self._recent = deque()
        self._started = time.monotonic()

    def process(self, pcm_bytes: bytes) -> dict:
        usable = len(pcm_bytes) // 2 * 2
        now = time.monotonic()
        if usable <= 0:
            return self._empty(now)

        samples = np.frombuffer(pcm_bytes[:usable], dtype="<i2")
        if len(samples) == 0:
            return self._empty(now)

        absolute = np.abs(samples.astype(np.int32))
        peak = float(absolute.max()) / 32768.0
        rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2))) / 32768.0
        clipped = int(np.count_nonzero(absolute >= 32767))

        self.total_samples += len(samples)
        self.clipped_samples_total += clipped
        peak_db = dbfs(peak)
        rms_db = dbfs(rms)
        self.max_peak_db = max(self.max_peak_db, peak_db)
        self._recent.append((now, peak_db, clipped))
        cutoff = now - self.hold_seconds
        while self._recent and self._recent[0][0] < cutoff:
            self._recent.popleft()

        held_peak = max((entry[1] for entry in self._recent), default=peak_db)
        recent_clipped = sum(entry[2] for entry in self._recent)
        return {
            "time": now,
            "stream_seconds": self.total_samples / self.sample_rate,
            "rms_db": rms_db,
            "peak_db": peak_db,
            "peak_hold_db": held_peak,
            "clip_samples": clipped,
            "clip_samples_recent": recent_clipped,
            "clip_samples_total": self.clipped_samples_total,
            "clip_fraction": clipped / len(samples),
            "max_peak_db": self.max_peak_db,
        }

    def _empty(self, now: float) -> dict:
        return {
            "time": now,
            "stream_seconds": self.total_samples / self.sample_rate,
            "rms_db": -math.inf,
            "peak_db": -math.inf,
            "peak_hold_db": -math.inf,
            "clip_samples": 0,
            "clip_samples_recent": 0,
            "clip_samples_total": self.clipped_samples_total,
            "clip_fraction": 0.0,
            "max_peak_db": self.max_peak_db,
        }


def dbfs(value: float) -> float:
    if value <= 0.0:
        return -math.inf
    return 20.0 * math.log10(value)
