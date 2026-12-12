"""Causal, single-channel sEMG detector. All times use the sample clock."""

from dataclasses import dataclass

import numpy as np
from scipy.signal import butter, sosfilt

FRAME_MS = 10
CALIBRATION_MS = 1000
QUIET_MS = 50


@dataclass(frozen=True)
class Burst:
    start_ms: int
    end_ms: int
    decision_ms: int

    @property
    def duration_ms(self) -> int:
        return self.end_ms - self.start_ms


class Detector:
    """Feed one 10 ms frame at a time, starting with one second of rest."""

    def __init__(self, rate: int):
        if rate < 1000 or rate % 100:
            raise ValueError(
                "sample rate must be a multiple of 100 Hz, at least 1000 Hz"
            )
        self.frame_size = rate // 100
        self._sos = butter(2, (30, 400), btype="bandpass", fs=rate, output="sos")
        self._zi = np.zeros((len(self._sos), 2))
        self._offset = None
        self._baseline = []
        self.on = self.off = self.rms = 0.0
        self.time_ms = 0
        self._start = None
        self._quiet = 0
        self._rearming = False

    def step(self, frame: np.ndarray, *, muted: bool = False) -> Burst | None:
        """Keep filtering during feedback, then require quiet before rearming."""
        if frame.shape != (self.frame_size,) or not np.isfinite(frame).all():
            raise ValueError(f"expected {self.frame_size} finite samples")
        if self._offset is None:
            self._offset = float(frame[0])
        filtered, self._zi = sosfilt(self._sos, frame - self._offset, zi=self._zi)
        self.rms = float(np.sqrt(np.mean(filtered**2)))
        self.time_ms += FRAME_MS

        if self.time_ms <= CALIBRATION_MS:
            if self.time_ms > 100:  # omit filter startup
                self._baseline.append(self.rms)
            if self.time_ms == CALIBRATION_MS:
                rest = float(np.median(self._baseline))
                if rest <= 0 or not np.isfinite(rest):
                    raise ValueError(
                        "invalid resting signal, check the calibration interval"
                    )
                self.on, self.off = 4 * rest, 2 * rest
            return None

        if muted:
            self._start = None
            self._quiet = 0
            self._rearming = True
            return None

        if self._rearming or self._start is not None:
            self._quiet = self._quiet + FRAME_MS if self.rms < self.off else 0
            if self._quiet < QUIET_MS:
                return None
            self._rearming = False
            start, self._start = self._start, None
            if start is not None:
                return Burst(start, self.time_ms - QUIET_MS, self.time_ms)
        elif self.rms >= self.on:
            self._start = self.time_ms - FRAME_MS
            self._quiet = 0
        return None
