"""Logical motor schedules only. No driver-specific voltage or waveform."""

from dataclasses import dataclass
from typing import Literal

Gesture = Literal["short", "hold"]


@dataclass(frozen=True)
class Pulse:
    site: int
    start_ms: int
    end_ms: int


def sweep(gesture: Gesture, start_ms: int) -> tuple[Pulse, ...]:
    sites = {"short": (1, 2, 3), "hold": (3, 2, 1)}[gesture]
    pulses = []
    for index, site in enumerate(sites):
        onset = start_ms + 100 * index
        pulses.append(Pulse(site, onset, onset + 80))
    return tuple(pulses)
