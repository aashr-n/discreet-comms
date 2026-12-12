"""Crossover test for cue-associated activity on a resting EMG band."""

import asyncio
import json
import random
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import sosfiltfilt

from .ble.band import CHANNELS, RATE, check_timing
from .experiment import devices, record_trial
from .handwriting import FILTER, SOURCE, WRITE, WRITE_PACKETS, Trial

CONDITIONS = ("silent", "1", "2", "3", "forward", "reverse")
POST = 800
FRAME = 40


def plan(rounds):
    rng = random.SystemRandom()
    return [rng.sample(CONDITIONS, len(CONDITIONS)) for _ in range(rounds)]


async def collect(path: Path, rounds: int, band_address: str, array_address: str):
    if path.exists():
        raise ValueError("Use a new coupling directory")
    order = plan(rounds)
    async with devices(band_address, array_address) as (band, array):
        path.mkdir(parents=True, exist_ok=False)
        metadata = {"version": 1, "source": SOURCE, "rate": RATE, "order": order}
        (path / "coupling.json").write_text(json.dumps(metadata, indent=2) + "\n")
        print(
            "Rest both hands. Keep still through all trials. Starting in 2 s.",
            flush=True,
        )
        await asyncio.sleep(2)
        i = 0
        for block in order:
            for cue in block:
                print(f"Trial {i + 1}/{rounds * len(CONDITIONS)}", flush=True)
                trial = await record_trial(band, array, "rest", cue, prompt=False)
                trial.save(path / f"{i:04}.npz")
                # Stop before another motor command if this trace is invalid.
                levels(trial)
                i += 1


def levels(trial: Trial) -> np.ndarray:
    """Mean square in 40 ms bins relative to the preceding quiet power."""
    trial.check()
    if trial.label != "rest":
        raise ValueError("Coupling trials require quiet rest")
    if trial.receipt.received_ns > trial.arrivals[WRITE_PACKETS + 24]:
        raise ValueError("Cue completed too late for the 400 ms comparison window")
    check_timing(trial.arrivals[WRITE_PACKETS:])
    quiet, response = trial.raw[WRITE - POST : WRITE], trial.raw[WRITE:]
    for interval in (quiet, response):
        if np.any(np.ptp(interval, axis=0) == 0):
            raise ValueError("Flat EMG during coupling test")
        if np.any(((interval == 0) | (interval == 255)).mean(axis=0) > 0.01):
            raise ValueError("Clipped EMG during coupling test")
    # Filter separately so a large cue cannot leak into its own baseline.
    power = np.mean(sosfiltfilt(FILTER, quiet.astype(float), axis=0) ** 2, axis=0)
    post = sosfiltfilt(FILTER, response.astype(float), axis=0)
    bins = np.mean(post.reshape(-1, FRAME, CHANNELS) ** 2, axis=1)
    return bins / power


@dataclass
class Comparison:
    relative_power: np.ndarray  # round, condition, time bin, channel
    receipt_ms: np.ndarray
    gaps_ms: np.ndarray

    def differences(self, start, stop):
        mean = self.relative_power[:, :, start // FRAME : stop // FRAME, :].mean(axis=2)
        # Pair each observation with the still, silent trial of the same round.
        return 10 * np.log10(
            np.maximum(mean, 1e-12) / np.maximum(mean[:, :1, :], 1e-12)
        )

    def report(self):
        lines = [
            f"Resting EMG compared with silence | rounds {len(self.relative_power)}",
            f"Largest packet interval {self.gaps_ms.max():.1f} ms",
            "Cue        Early dB   Late dB   Reply ms   Early change by channel in dB (CH0–7)",
        ]
        early = np.median(self.differences(0, 400), axis=0)
        late = np.median(self.differences(480, 760), axis=0)
        for i, name in enumerate(CONDITIONS[1:], 1):
            text = " ".join(f"{v:+5.1f}" for v in early[i])
            lines.append(
                f"{name:<9} {early[i].max():+8.1f} {late[i].max():+9.1f} {np.median(self.receipt_ms[:, i]):10.1f}   {text}"
            )
        lines.extend(
            [
                "Early and late columns show the largest channel median over 0–400 and 480–760 ms.",
                "Reply time includes BLE and execution. Changes can include movement or reflexes.",
            ]
        )
        return "\n".join(lines)

    def plot(self, path):
        from matplotlib import pyplot as plt

        data = np.stack(
            [
                np.median(self.differences(t, t + FRAME), axis=0)[1:]
                for t in range(0, POST, FRAME)
            ],
            axis=-1,
        )
        fig, axes = plt.subplots(
            len(CONDITIONS) - 1, 1, sharex=True, figsize=(9, 8), layout="constrained"
        )
        for name, arr, ax in zip(CONDITIONS[1:], data, axes):
            chart = ax.imshow(
                arr,
                aspect="auto",
                cmap="RdBu_r",
                vmin=-12,
                vmax=12,
                extent=(0, POST, 7.5, -0.5),
                interpolation="nearest",
            )
            ax.set(
                yticks=range(CHANNELS),
                ylabel=f"site {name}" if name.isdigit() else name,
            )
            ax.tick_params(axis="y", labelsize=8)
            ax.axvline(400, color="#374857", lw=0.8)
            ax.axvline(480, color="#374857", lw=0.8, ls="--")
        axes[-1].set_xlabel("Time after pre-cue EMG window (ms)")
        fig.colorbar(
            chart, ax=axes, shrink=0.65, label="Median change vs silent control (dB)"
        )
        fig.suptitle(
            f"Resting EMG on channels 0–7   /   {len(self.relative_power)} paired rounds"
        )
        fig.savefig(path, dpi=140)
        plt.close(fig)


def compare(path: Path):
    meta = json.loads((path / "coupling.json").read_text())
    if (meta["version"], meta["source"], meta["rate"]) != (1, SOURCE, RATE):
        raise ValueError("Unsupported coupling format")
    order = meta["order"]
    if not order or any(sorted(block) != sorted(CONDITIONS) for block in order):
        raise ValueError("Incomplete or unbalanced coupling plan")
    times = np.empty((len(order), len(CONDITIONS)))
    gaps = np.empty_like(times)
    power = np.empty((*times.shape, POST // FRAME, CHANNELS))
    previous = -1
    for row, block in enumerate(order):
        for index, cue in enumerate(block):
            file = path / f"{row * len(CONDITIONS) + index:04}.npz"
            trial = Trial.load(file)
            if trial.receipt.cue != cue or trial.prompt_ns <= previous:
                raise ValueError(f"Unexpected cue or overlapping recording in {file}")
            previous = trial.arrivals[-1]
            col = CONDITIONS.index(cue)
            power[row, col] = levels(trial)
            times[row, col] = (trial.receipt.received_ns - trial.receipt.sent_ns) / 1e6
            gaps[row, col] = np.max(np.diff(trial.arrivals)) / 1e6
    return Comparison(power, times, gaps)
