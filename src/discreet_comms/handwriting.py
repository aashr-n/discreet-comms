"""Personal isolated-character experiment, including two no-digit controls."""

import json
import random
import uuid
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt
from sklearn.linear_model import RidgeClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .ble.array import Receipt
from .ble.band import CHANNELS, RATE, ROWS, check_timing

DIGITS = tuple("0123456789")
LABELS = DIGITS + ("rest", "motion")
WRITE_PACKETS = 100
TRIAL_PACKETS = 150
WRITE = WRITE_PACKETS * ROWS
TOTAL = TRIAL_PACKETS * ROWS
FILTER = butter(3, (30, 400), btype="bandpass", fs=RATE, output="sos")
SOURCE = "gForcePro+"
SYNTHETIC = "synthetic"


def prompts(rounds: int, seed: int, feedback: bool):
    """Balance silent and cued exposures within each class over pairs of rounds."""
    if rounds < 1:
        raise ValueError("At least one round required")
    rng = random.Random(seed)
    order = list(LABELS)
    rng.shuffle(order)
    for i in range(rounds):
        block = []
        for index, label in enumerate(order):
            cue = "silent"
            if feedback and (i + index) % 2:
                cue = ("forward", "reverse")[(index // 2 + i // 2) % 2]
            block.append((label, cue))
        rng.shuffle(block)
        yield from block


@dataclass(frozen=True)
class Trial:
    label: str
    raw: np.ndarray
    arrivals: np.ndarray
    prompt_ns: int
    receipt: Receipt

    def check(self):
        if (
            self.label not in LABELS
            or self.raw.shape != (TOTAL, CHANNELS)
            or self.raw.dtype != np.uint8
        ):
            raise ValueError("Invalid label or raw EMG format")
        if self.arrivals.shape != (TRIAL_PACKETS,) or self.arrivals.dtype != np.int64:
            raise ValueError("Invalid packet timestamps")
        check_timing(self.arrivals)
        check_timing(self.arrivals[:WRITE_PACKETS])
        if not 0 <= self.arrivals[0] - self.prompt_ns <= 120_000_000:
            raise ValueError("EMG timing does not match prompt")
        r = self.receipt
        if (
            not self.arrivals[WRITE_PACKETS - 1]
            <= r.sent_ns
            <= r.received_ns
            <= self.arrivals[-1]
        ):
            raise ValueError("Feedback interval outside the post-writing window")
        r.validate()

    def save(self, path: Path):
        self.check()
        r = self.receipt
        with path.open("xb") as f:
            np.savez_compressed(
                f,
                label=self.label,
                raw=self.raw,
                arrival_ns=self.arrivals,
                prompt_ns=self.prompt_ns,
                cue=r.cue,
                sent_ns=r.sent_ns,
                received_ns=r.received_ns,
                edges_ms=np.array(r.edges_ms, dtype=np.uint16),
            )

    @classmethod
    def load(cls, path: Path):
        with np.load(path, allow_pickle=False) as f:
            receipt = Receipt(
                str(f["cue"]),
                int(f["sent_ns"]),
                int(f["received_ns"]),
                tuple(f["edges_ms"].tolist()),
            )
            trial = cls(
                str(f["label"]), f["raw"], f["arrival_ns"], int(f["prompt_ns"]), receipt
            )
        trial.check()
        return trial


@dataclass
class Session:
    id: str
    source: str
    trials: list[Trial]

    @staticmethod
    def create(path: Path, source: str, rounds: int, seed: int, feedback: bool):
        path.mkdir(parents=True, exist_ok=False)
        meta = {
            "version": 1,
            "id": str(uuid.uuid4()),
            "source": source,
            "rate": RATE,
            "channels": CHANNELS,
            "rounds": rounds,
            "seed": seed,
            "feedback": feedback,
        }
        (path / "session.json").write_text(json.dumps(meta, indent=2) + "\n")

    @classmethod
    def load(cls, path: Path):
        meta = json.loads((path / "session.json").read_text())
        if (meta["version"], meta["rate"], meta["channels"]) != (
            1,
            RATE,
            CHANNELS,
        ) or meta["source"] not in (SOURCE, SYNTHETIC):
            raise ValueError("Unsupported session format")
        trials = []
        for index, (label, cue) in enumerate(
            prompts(meta["rounds"], meta["seed"], meta["feedback"])
        ):
            file = path / f"{index:04}.npz"
            if not file.is_file():
                raise ValueError(f"Incomplete session. Missing {file}")
            trial = Trial.load(file)
            if (trial.label, trial.receipt.cue) != (label, cue):
                raise ValueError(f"Prompt mismatch in {file}")
            trials.append(trial)
        return cls(meta["id"], meta["source"], trials)


def features(raw):
    """Use only the writing interval, never the motor response or the label."""
    if raw.shape != (WRITE, CHANNELS) or raw.dtype != np.uint8:
        raise ValueError("Expected 1600 raw 8-bit samples per channel")
    if np.any(np.ptp(raw, axis=0) == 0):
        raise ValueError("Flat EMG channel. Recheck contact.")
    if np.any(((raw == 0) | (raw == 255)).mean(axis=0) > 0.01):
        raise ValueError("Clipped EMG channel. Recheck contact.")
    x = sosfiltfilt(FILTER, raw.astype(float), axis=0)
    # 50 ms frames pooled at several time scales retain stroke order while
    # tolerating small differences in start time and writing speed.
    power = (x.reshape(32, 50, CHANNELS) ** 2).mean(axis=1)
    parts = []
    for bins in (1, 4, 8):
        p = np.log1p(power.reshape(bins, -1, CHANNELS).mean(axis=1))
        parts.append(p.ravel())
    return np.concatenate(parts)


class Reader:
    def __init__(self, training: Session):
        self.training = training
        self.model = make_pipeline(StandardScaler(), RidgeClassifier(alpha=30))
        self.model.fit(
            [features(t.raw[:WRITE]) for t in training.trials],
            [t.label for t in training.trials],
        )

    def predict(self, raw):
        scores = self.model.decision_function([features(raw)])[0]
        second, best = np.argsort(scores)[-2:]
        # A score gap is a heuristic, not a calibrated probability.
        gap = float(scores[best] - scores[second])
        label = str(self.model.classes_[best]) if gap >= 0.15 else "?"
        return label, gap

    def evaluate(self, test: Session):
        train = self.training
        if train.id == test.id or train.source != test.source:
            raise ValueError("Use distinct sessions from the same source")
        names = LABELS + ("?",)
        matrix = np.zeros((len(LABELS), len(names)), dtype=int)
        for t in test.trials:
            label, _ = self.predict(t.raw[:WRITE])
            matrix[LABELS.index(t.label), names.index(label)] += 1
        return matrix


def report(training: Session, test: Session) -> str:
    m = Reader(training).evaluate(test)
    n = len(DIGITS)
    lines = [
        f"{training.source} | train {len(training.trials)} | held out {len(test.trials)}",
        "True label at left, predictions across columns. ? means low margin.",
        "        " + "".join(f"{label:>7}" for label in LABELS + ("?",)),
    ]
    for label, row in zip(LABELS, m):
        lines.append(f"{label:>8}" + "".join(f"{v:7}" for v in row))
    lines.append(
        f"Digits correct {np.trace(m[:n, :n])}/{m[:n].sum()} ({np.trace(m[:n, :n]) / m[:n].sum():.1%})"
    )
    for i in range(n, len(LABELS)):
        lines.append(
            f"False digits during {LABELS[i]} {m[i, :n].sum()}/{m[i].sum()} windows"
        )
    for cue in ("silent", "forward", "reverse"):
        trials = [t for t in test.trials if t.receipt.cue == cue]
        if trials:
            # Compare with silent controls. The interval includes release activity.
            levels = [
                np.mean(sosfiltfilt(FILTER, t.raw[WRITE:].astype(float), axis=0) ** 2)
                ** 0.5
                for t in trials
            ]
            lines.append(
                f"{cue} post-writing median RMS {np.median(levels):.2f} counts ({len(trials)} trials)"
            )
    if training.source == SYNTHETIC:
        lines.append(
            "Synthetic patterns only. No human handwriting or physical array measured."
        )
    return "\n".join(lines)


def simulate(path: Path, rounds: int, seed: int):
    """Pipeline fixture. Labels map to invented pairs of muscle bursts."""
    Session.create(path, SYNTHETIC, rounds, seed, False)
    rng = np.random.default_rng(seed)
    x = np.arange(TOTAL)
    for i, (label, _) in enumerate(prompts(rounds, seed, False)):
        scale = np.full((TOTAL, CHANNELS), 2.0)
        if label in DIGITS:
            d = int(label)
            for channel, center in (
                (d % CHANNELS, 450),
                ((d * 3 + d // CHANNELS) % CHANNELS, 1000),
            ):
                scale[:, channel] += 12 * np.exp(
                    -(((x - center - rng.normal(0, 65)) / 175) ** 2)
                )
        if label == "motion":
            scale[:WRITE] += 5
        raw = np.clip(np.rint(rng.normal(128, scale)), 0, 255).astype(np.uint8)
        start = i * 3_000_000_000
        arrivals = start + np.arange(2, TRIAL_PACKETS + 2, dtype=np.int64) * 16_000_000
        stop = int(arrivals[WRITE_PACKETS - 1])
        trial = Trial(label, raw, arrivals, start, Receipt("silent", stop, stop, ()))
        trial.save(path / f"{i:04}.npz")
