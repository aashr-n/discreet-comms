"""Replay one raw EMG channel into a virtual three-site array."""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .dsp.emg import CALIBRATION_MS, FRAME_MS, Burst, Detector
from .haptics.sweep import Gesture, Pulse, sweep

DEMO_RATE = 2000
SPIKE_S = 1.15
PICKUP_S = (1.68, 3.16)


@dataclass(frozen=True)
class Command:
    burst: Burst
    gesture: Gesture
    pulses: tuple[Pulse, ...]


@dataclass(frozen=True)
class Replay:
    rms: np.ndarray
    on: float
    off: float
    commands: list[Command]


def classify(duration_ms: int) -> Gesture | None:
    # Leave a dead zone between gestures instead of guessing at the boundary.
    if 80 <= duration_ms <= 300:
        return "short"
    if 450 <= duration_ms <= 1200:
        return "hold"
    return None


def replay(samples: np.ndarray, rate: int) -> Replay:
    detector = Detector(rate)
    if samples.ndim != 1 or not np.isfinite(samples).all():
        raise ValueError("expected one channel of finite EMG values")
    count = len(samples) // detector.frame_size
    if count <= CALIBRATION_MS // FRAME_MS:
        raise ValueError(
            "include one second of rest followed by at least 10 ms of data"
        )
    rms = np.empty(count)
    commands = []
    mute_until = 0
    for i, frame in enumerate(
        samples[: count * detector.frame_size].reshape(count, -1)
    ):
        burst = detector.step(frame, muted=detector.time_ms < mute_until)
        rms[i] = detector.rms
        if burst is None:
            continue
        gesture = classify(burst.duration_ms)
        if gesture is not None:
            pulses = sweep(gesture, burst.decision_ms)
            commands.append(Command(burst, gesture, pulses))
            mute_until = pulses[-1].end_ms
    return Replay(rms, detector.on, detector.off, commands)


def recording(path: Path) -> np.ndarray:
    """Require explicit sample indices so dropped packets cannot shorten a hold."""
    with path.open(encoding="utf-8-sig") as source:
        if source.readline().strip() != "sample,emg":
            raise ValueError("expected CSV header sample,emg")
        data = np.loadtxt(source, delimiter=",", ndmin=2, comments=None)
    if data.shape[1] != 2 or not np.array_equal(data[:, 0], np.arange(len(data))):
        raise ValueError("expected two columns with consecutive sample indices from 0")
    return data[:, 1]


def demo(rate: int = DEMO_RATE) -> np.ndarray:
    """Seeded noise bursts with a spike and simulated motor pickup."""
    rng = np.random.default_rng(17)
    t = np.arange(4 * rate) / rate
    samples = rng.normal(size=len(t))
    for start, end in [(1.4, 1.58), (2.4, 3.05)]:
        active = (t >= start) & (t < end)
        samples[active] += rng.normal(0, 12, active.sum())
    samples[round(SPIKE_S * rate)] += 70
    for start in PICKUP_S:
        pickup = (t >= start) & (t < start + 0.2)
        samples[pickup] += 10 * np.sin(2 * np.pi * 170 * t[pickup])
    return samples
