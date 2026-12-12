"""Render the detector's actual envelope and planned pulse times without a GUI."""

from pathlib import Path

import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Patch

from .bench import PICKUP_S, SPIKE_S, Replay
from .dsp.emg import CALIBRATION_MS, FRAME_MS

INK = "#172e46"
COLORS = {"short": "#007d70", "hold": "#7250b5"}


def plot(result: Replay, path: Path, *, synthetic: bool) -> None:
    source = "Synthetic demo" if synthetic else "CSV replay"
    fig = Figure(figsize=(11, 5.2), facecolor="white")
    signal, motors = fig.subplots(2, sharex=True, height_ratios=(2, 1))
    fig.subplots_adjust(left=0.085, right=0.97, bottom=0.14, top=0.79, hspace=0.27)
    fig.text(
        0.085,
        0.91,
        "Forearm EMG  →  Vibrotactile array",
        fontsize=19,
        weight="bold",
        color=INK,
    )
    fig.text(0.97, 0.915, f"{source}   /   Virtual output", ha="right", color=INK)
    for ax in (signal, motors):
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=8, colors=INK)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#e4eaf1")
        ax.axvspan(0, CALIBRATION_MS / 1000, color="#edf2f7", zorder=-1)
    times = np.arange(len(result.rms) + 1) * FRAME_MS / 1000
    signal.set_xlim(0, times[-1])
    signal.stairs(result.rms, times, color=INK, linewidth=1.1)
    signal.set_ylabel("RMS amplitude", color=INK, labelpad=10)
    on = signal.axhline(result.on, color="#bd5628", ls="--", lw=1.2, label="Trigger")
    off = signal.axhline(result.off, color="#677686", ls=":", lw=1.2, label="Release")
    signal.set_ylim(bottom=0)
    if synthetic:
        signal.text(SPIKE_S, 10.4, "Spike", ha="center", color=INK, fontsize=9)
        for start in PICKUP_S:
            signal.text(
                start + 0.1, 8.4, "Motor pickup", ha="center", color=INK, fontsize=9
            )
    motors.set_yticks([1, 2, 3], ["Site 1", "Site 2", "Site 3"])
    motors.set_ylim(3.5, 0.5)
    motors.set_xlabel("Time (s)", color=INK, labelpad=8)
    for site in (1, 2, 3):
        motors.axhline(site, color="#e4eaf1", zorder=-1)
    for command in result.commands:
        color = COLORS[command.gesture]
        burst = command.burst
        signal.axvspan(
            burst.start_ms / 1000, burst.end_ms / 1000, color=color, alpha=0.16
        )
        motors.axvline(burst.decision_ms / 1000, color=color, lw=1, ls=":")
        for pulse in command.pulses:
            motors.barh(
                pulse.site,
                (pulse.end_ms - pulse.start_ms) / 1000,
                left=pulse.start_ms / 1000,
                height=0.64,
                color=color,
            )
    fig.legend(
        handles=[
            Patch(color="#edf2f7", label="Rest calibration"),
            on,
            off,
            Patch(color=COLORS["short"], label="Short  1 → 2 → 3"),
            Patch(color=COLORS["hold"], label="Hold  3 → 2 → 1"),
        ],
        loc="upper left",
        bbox_to_anchor=(0.075, 0.89),
        frameon=False,
        ncols=5,
        labelcolor=INK,
    )
    fig.savefig(path, dpi=140)
