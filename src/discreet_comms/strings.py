"""Experimental unpaced digit strings. No prompt or length enters the decoder."""

import asyncio
import random
import time
from dataclasses import dataclass

import numpy as np
from scipy.signal import sosfiltfilt

from .ble.array import Receipt
from .ble.band import CHANNELS, ROWS
from .handwriting import DIGITS, FILTER, WRITE, Reader

PACKETS = 300
FRAME = 40  # ms at 1 kHz


def distance(reference: str, predicted: str) -> int:
    """Levenshtein distance. A rejection is an explicit '?' in the prediction."""
    row = list(range(len(predicted) + 1))
    for i, actual in enumerate(reference, 1):
        previous, row = row, [i]
        for j, guess in enumerate(predicted, 1):
            row.append(
                min(
                    previous[j] + 1, row[-1] + 1, previous[j - 1] + int(guess != actual)
                )
            )
    return row[-1]


def envelope(raw):
    filtered = sosfiltfilt(FILTER, raw.astype(float), axis=0)
    return np.mean(filtered.reshape(-1, FRAME, CHANNELS) ** 2, axis=1) ** 0.5


@dataclass(frozen=True)
class Result:
    text: str
    intervals: list[tuple[int, int]]

    @property
    def cue(self):
        return "forward" if self.text and "?" not in self.text else "reverse"


class StringReader:
    def __init__(self, reader: Reader):
        self.reader = reader
        quiet = [t.raw[:WRITE] for t in reader.training.trials if t.label == "rest"]
        self.background = quiet[0]
        rest = np.concatenate([envelope(x) for x in quiet])
        self.baseline = np.maximum(np.median(rest, axis=0), 0.5)
        self.threshold = max(2.0, float(np.quantile(self.activity(rest), 0.995)) * 1.15)
        # Learn how long the wearer pauses *inside* one isolated character.
        # Bound the estimate so one noisy trial cannot merge an entire string.
        gaps = []
        for trial in reader.training.trials:
            if trial.label in DIGITS:
                frames = self.active_frames(trial.raw[:WRITE])
                if len(frames) >= 2:
                    gaps.append(np.diff(frames).max() - 1)
        if not gaps:
            raise ValueError(
                "No distinct writing bursts in training. Check the band signal."
            )
        self.max_gap = int(np.clip(np.ceil(np.quantile(gaps, 0.95)), 3, 9))

    def activity(self, rms):
        return np.mean(np.sort(rms / self.baseline, axis=1)[:, -2:], axis=1)

    def active_frames(self, raw):
        return np.flatnonzero(self.activity(envelope(raw)) >= self.threshold)

    def boundaries(self, raw):
        frames = self.active_frames(raw)
        groups = np.split(
            frames, np.flatnonzero(np.diff(frames) > self.max_gap + 1) + 1
        )
        return [
            (int(g[0]) * FRAME, (int(g[-1]) + 1) * FRAME) for g in groups if g.size >= 2
        ]

    def decode(self, raw):
        if raw.shape != (PACKETS * ROWS, CHANNELS) or raw.dtype != np.uint8:
            raise ValueError("Expected one 4.8 s raw EMG string")
        if np.any(np.ptp(raw, axis=0) == 0) or np.any(
            ((raw == 0) | (raw == 255)).mean(axis=0) > 0.01
        ):
            raise ValueError("Flat or clipped signal during string")
        intervals = self.boundaries(raw)
        text = ""
        for start, end in intervals:
            duration = end - start
            if start == 0 or end == len(raw) or duration > WRITE:
                text += "?"
                continue
            # Isolate each active interval so its neighbors cannot leak into
            # the fixed-length digit classifier. Match the resting DC offset.
            padded = self.background.copy()
            offset = (WRITE - duration) // 2
            segment = raw[start:end].astype(float)
            segment += np.median(padded, axis=0) - np.median(segment, axis=0)
            padded[offset : offset + duration] = np.clip(segment, 0, 255)
            label, _ = self.reader.predict(padded)
            text += label if label in DIGITS else "?"
        return Result(text, intervals)


def paired_prompts(pairs: int):
    """A cue after trial i is the experimental condition for trial i+1."""
    rng = random.SystemRandom()
    # Balance which condition goes first to limit the effect of repetition.
    orders = [bool(i % 2) for i in range(pairs)]
    if rng.choice((True, False)):
        orders = [not first for first in orders]
    rng.shuffle(orders)
    targets = ["".join(rng.choices(DIGITS, k=3))]  # unscored lead-in
    vibrate = []
    for first in orders:
        target = "".join(rng.choices(DIGITS, k=3))
        targets.extend((target, target))
        vibrate.extend((first, not first))
    vibrate.append(False)
    return list(zip(targets, vibrate, strict=True))


async def strings(band, array, reader, path, trials, pairs=None):
    """One GO per whole string. Store the waveform and clock data for review."""
    decoder = StringReader(reader)
    path.mkdir(parents=True, exist_ok=False)
    edits = characters = 0
    previous = "none"
    paired_errors = {"silent": [], "feedback": []}
    if pairs:
        schedule = paired_prompts(pairs)
    else:
        rng = random.SystemRandom()
        schedule = [
            ("".join(rng.choices(DIGITS, k=3)) if trials else "", True)
            for _ in range(trials or 1)
        ]
    for i, (target, vibrate) in enumerate(schedule):
        print(
            f"Prepare {target or 'your string'}. Leave a brief pause between digits.",
            flush=True,
        )
        await asyncio.sleep(1)
        print("GO", flush=True)
        start = time.monotonic_ns()
        raw, stamps = await band.window(start, PACKETS)
        print("Relax", flush=True)
        result = decoder.decode(raw)
        if vibrate:
            receipt = await array.play(result.cue)
        else:
            now = time.monotonic_ns()
            receipt = Receipt("silent", now, now, ())
        trace, arrivals = await band.window(start, PACKETS + 50)
        if not np.array_equal(stamps, arrivals[:PACKETS]) or not np.array_equal(
            raw, trace[: len(raw)]
        ):
            raise ValueError("String buffer changed before recording")
        if not stamps[-1] <= receipt.sent_ns <= receipt.received_ns <= arrivals[-1]:
            raise ValueError("Cue outside the post-writing interval")
        with (path / f"{i:04}.npz").open("xb") as f:
            np.savez_compressed(
                f,
                raw=trace,
                arrival_ns=arrivals,
                prompt_ns=start,
                training_id=reader.training.id,
                target=target,
                prediction=result.text,
                previous_cue=previous,
                pair=(i - 1) // 2 if pairs else -1,
                intervals=np.array(result.intervals, dtype=int).reshape(-1, 2),
                cue=receipt.cue,
                sent_ns=receipt.sent_ns,
                received_ns=receipt.received_ns,
                edges_ms=receipt.edges_ms,
            )
        if pairs:
            if i:
                key = "silent" if previous == "silent" else "feedback"
                paired_errors[key].append(distance(target, result.text))
            previous = receipt.cue
            continue
        previous = receipt.cue
        print(f"Read {result.text or '(empty)'}. Feedback {receipt.cue}.")
        if trials:
            edits += distance(target, result.text)
            characters += len(target)
            print(
                f"Character error rate so far {edits}/{characters} ({edits / characters:.1%})"
            )
    if pairs:
        for condition, costs in paired_errors.items():
            errors = sum(costs)
            print(
                f"After {condition}   {errors}/{3 * pairs} character edits ({errors / (3 * pairs):.1%})"
            )
        change = np.subtract(paired_errors["feedback"], paired_errors["silent"])
        print(
            f"After feedback, {sum(change > 0)} strings had more errors, {sum(change < 0)} fewer and {sum(change == 0)} tied."
        )
