"""Evaluate a synchronous scope export independently of the BLE receipt."""

import itertools
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .sweep import Pulse, sweep


@dataclass(frozen=True)
class Response:
    onset_ms: int
    end_ms: int
    peak_rms: float
    floor_rms: float


def response(time_ms, sensor):
    """Estimate response in 10 ms bins, with time zero at the first rising edge."""
    # Remove the DC offset. A measured noise floor prevents a stuck or
    # heavily quantized sensor from appearing to have infinite contrast.
    edges = np.arange(-150, 401, 10)
    indices = np.searchsorted(time_ms, edges - 1e-6)
    centered = sensor - np.mean(sensor[indices[0] : indices[15]])
    rms = np.array(
        [np.sqrt(np.mean(centered[a:b] ** 2)) for a, b in itertools.pairwise(indices)]
    )
    floor = np.median(rms[:15])
    if floor <= 0 or not np.all(np.isfinite(rms)):
        raise ValueError(
            "Missing vibration noise floor. Check the sensor and resolution."
        )
    if rms[:15].max() >= 4 * floor:
        raise ValueError("Movement in the pre-trigger interval")
    high = rms[15:] >= 4 * floor
    onsets = np.flatnonzero(high[:-1] & high[1:])
    if not onsets.size or onsets[0] >= 10:
        raise ValueError("No sustained vibration response in the first 100 ms")
    above = np.flatnonzero(rms[15:] >= 2 * floor)
    end = int(above[-1] + 1) * 10
    if end > 370:
        raise ValueError("Vibration failed to settle by 370 ms")
    return Response(int(onsets[0]) * 10, end, float(rms[15:].max()), float(floor))


@dataclass(frozen=True)
class MeasuredPulse:
    site: int
    start_ms: float
    end_ms: float


@dataclass(frozen=True)
class Trace:
    pulses: tuple[MeasuredPulse, ...]
    rail: tuple[float, float] | None
    motion: Response | None

    def report(self):
        lines = [
            f"Site {p.site}   {p.start_ms:.2f}–{p.end_ms:.2f} ms   high {p.end_ms - p.start_ms:.2f} ms"
            for p in self.pulses
        ]
        if self.rail:
            lines.append(
                f"VM {self.rail[0]:.3f}–{self.rail[1]:.3f} V over sampled trace"
            )
        else:
            lines.append("No supply trace")
        if self.motion:
            motion = self.motion
            lines.append(
                f"Vibration onset ~{motion.onset_ms} ms, last active bin ends at {motion.end_ms} ms"
            )
            lines.append(
                f"Peak/floor RMS {motion.peak_rms / motion.floor_rms:.1f}×, 10 ms bins"
            )
            if motion.end_ms > 100:
                lines.append(
                    "Residual vibration after the next scheduled site onset. Review sweep spacing."
                )
        else:
            lines.append("No mechanical measurement")
        return "\n".join(lines)


def analyze(path: Path, cue: str) -> Trace:
    with path.open(encoding="utf-8-sig") as file:
        fields = [s.strip().lower() for s in file.readline().split(",")]
        extra = fields[4:]
        volts = fields[1:4] == ["d9_v", "d10_v", "d11_v"]
        if (
            fields[0] != "time_s"
            or (not volts and fields[1:4] != ["d9", "d10", "d11"])
            or len(set(fields)) != len(fields)
            or set(extra) - {"vm_v", "vibration"}
        ):
            raise ValueError(
                "Expected time_s,d9,d10,d11 with optional vm_v and vibration"
            )
        data = np.loadtxt(file, delimiter=",", comments=None, ndmin=2)
    if data.shape[1] != len(fields) or len(data) < 2 or not np.isfinite(data).all():
        raise ValueError("Incomplete or non-finite scope data")
    times = (data[:, 0] - data[0, 0]) * 1000
    dt = np.diff(times)
    period = np.median(dt)
    if period <= 0 or period > 0.50001 or np.max(np.abs(dt - period)) > 0.05 * period:
        raise ValueError("Use a uniform, gap-free trace at 2 kHz or faster")
    logic = data[:, 1:4]
    if not volts and not np.isin(logic, (0, 1)).all():
        raise ValueError("Expected binary GPIO levels. Use d9_v,d10_v,d11_v for volts.")
    high = logic > (1.65 if volts else 0.5)
    if high[0].any() or high[-1].any():
        raise ValueError("Trace must begin and end with all pins low")
    if np.any(high.sum(axis=1) > 1):
        raise ValueError("Simultaneous motor drive")
    rows, sites = np.nonzero(high[1:] != high[:-1])
    expected = (
        sweep("short" if cue == "forward" else "hold", 0)
        if cue in ("forward", "reverse")
        else (Pulse(int(cue), 0, 80),)
    )
    if len(rows) != 2 * len(expected):
        raise ValueError(
            "Unexpected pulse count. Check for glitches or missing outputs."
        )
    onset = times[rows[0] + 1]
    if onset < 149.999 or times[-1] - onset < 399.999:
        raise ValueError("Include 150 ms before and 400 ms after the first rising edge")
    relative = times - onset
    pulses = []
    for n, pulse in enumerate(expected):
        i = 2 * n
        if not np.all(sites[i : i + 2] + 1 == pulse.site):
            raise ValueError("Unexpected drive order. Check GPIO assignments.")
        start, end = relative[rows[i : i + 2] + 1]
        if (
            max(
                abs(start - pulse.start_ms),
                abs(end - pulse.end_ms),
                abs(end - start - 80),
            )
            > 10 + period
        ):
            raise ValueError(f"Site {pulse.site} misses the pulse timing tolerance")
        pulses.append(MeasuredPulse(pulse.site, float(start), float(end)))
    rail = motion = None
    if "vm_v" in extra:
        vm = data[:, fields.index("vm_v")]
        rail = (float(vm.min()), float(vm.max()))
        if rail[0] < 3.0 or rail[1] > 3.8:
            raise ValueError(
                f"VM outside 3.0–3.8 V. Measured {rail[0]:.3f}–{rail[1]:.3f} V"
            )
    if "vibration" in extra:
        if len(pulses) > 1:
            raise ValueError(
                "Measure vibration one site at a time to isolate its decay"
            )
        motion = response(relative, data[:, fields.index("vibration")])
    return Trace(tuple(pulses), rail, motion)
