"""Live BLE experiments and independent, blinded sweep identification."""

import asyncio
import json
import random
import time
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import asdict

import numpy as np
from bleak import BleakScanner
from scipy.signal import sosfiltfilt

from .ble.array import Receipt, array_connection
from .ble.band import band_connection, check_timing
from .handwriting import (
    DIGITS,
    FILTER,
    LABELS,
    SOURCE,
    TRIAL_PACKETS,
    WRITE,
    WRITE_PACKETS,
    Reader,
    Session,
    Trial,
    features,
    prompts,
)


async def scan():
    for device in await BleakScanner.discover(timeout=6):
        print(device.address, device.name or "(unnamed)")


@asynccontextmanager
async def devices(band_address: str | None, array_address: str | None):
    """Resolve both addresses before connecting, then start EMG before arming."""
    for address in (band_address, array_address):
        if address is not None and not address.strip():
            raise ValueError("Empty BLE address. Run scan and set the device address.")
    band_target, array_target = band_address, array_address
    if band_address and array_address:
        if band_address.casefold() == array_address.casefold():
            raise ValueError("The band and array need different BLE addresses")
        # Passing a string to BleakClient starts a second implicit scan. Some
        # adapters cannot sustain a raw EMG stream during that scan.
        nearby = {
            d.address.casefold(): d for d in await BleakScanner.discover(timeout=6)
        }
        for role, address in (("band", band_address), ("array", array_address)):
            if address.casefold() not in nearby:
                raise ValueError(
                    f"Cannot find {role} {address}. Check power and run scan."
                )
        band_target = nearby[band_address.casefold()]
        array_target = nearby[array_address.casefold()]

    async with AsyncExitStack() as stack:
        array = band = None
        if array_target:
            array = await stack.enter_async_context(array_connection(array_target))
        if band_target:
            band = await stack.enter_async_context(band_connection(band_target))
        if array:
            await stack.enter_async_context(array.armed())
        yield band, array


async def signal(band):
    levels = []
    for action in ("Keep still", "Write several tiny digits"):
        print(f"{action}. Start in one second.", flush=True)
        await asyncio.sleep(1)
        print("GO", flush=True)
        raw, stamps = await band.window(time.monotonic_ns(), 250)
        print(
            f"Stop. {check_timing(stamps):.1f} Hz, longest packet interval {np.diff(stamps).max() / 1e6:.1f} ms"
        )
        data = sosfiltfilt(FILTER, raw.astype(float), axis=0)
        rms = np.mean(data**2, axis=0) ** 0.5
        levels.append(rms)
        clipping = ((raw == 0) | (raw == 255)).mean(axis=0)
        for i, value in enumerate(rms):
            print(f"CH{i}  RMS {value:6.2f} counts   at rails {clipping[i]:6.2%}")
        if np.any(np.ptp(raw, axis=0) == 0) or np.any(clipping > 0.01):
            raise ValueError("Flat or clipped signal. Check band fit and repeat.")
    print("Active / quiet RMS by channel", np.round(levels[1] / levels[0], 2))


async def study(array, path, rounds):
    """Hide the assigned direction until the response is recorded."""
    path.parent.mkdir(parents=True, exist_ok=True)
    sequence = ["forward", "reverse"] * rounds
    random.SystemRandom().shuffle(sequence)
    responses = {"f": "forward", "r": "reverse", "?": "unsure"}
    correct = unsure = 0
    with path.open("x") as f:
        for index, cue in enumerate(sequence, start=1):
            print(f"Sweep {index}/{len(sequence)}", flush=True)
            receipt = await array.play(cue)
            answer = ""
            while answer not in responses:
                # The controller has reported completion. No EMG stream is active here.
                answer = input("1→3 [f], 3→1 [r], unsure [?] > ").strip().lower()
            response = responses[answer]
            correct += int(response == cue)
            unsure += int(response == "unsure")
            print(
                json.dumps({**asdict(receipt), "response": response}),
                file=f,
                flush=True,
            )
            await asyncio.sleep(0.8)
    print(
        f"Correct {correct}/{len(sequence)} including {unsure} unsure in the denominator."
    )


async def record_trial(band, array, label, cue, *, prompt=True):
    start = time.monotonic_ns()
    before, pre_times = await band.window(start, WRITE_PACKETS)
    if prompt:
        print("Relax", flush=True)
    if cue == "silent":
        now = time.monotonic_ns()
        receipt = Receipt("silent", now, now, ())
    else:
        receipt = await array.play(cue)
    raw, stamps = await band.window(start, TRIAL_PACKETS)
    if not np.array_equal(stamps[:WRITE_PACKETS], pre_times) or not np.array_equal(
        raw[:WRITE], before
    ):
        raise ValueError("EMG data shifted while awaiting feedback")
    return Trial(label, raw, stamps, start, receipt)


async def capture(band, array, path, rounds, seed):
    feedback = array is not None
    Session.create(path, SOURCE, rounds, seed, feedback)
    print(
        "Write one tiny digit per GO. For rest stay still. For motion move without writing."
    )
    for i, (label, cue) in enumerate(prompts(rounds, seed, feedback)):
        print(f"{i + 1}/{rounds * len(LABELS)}  Prepare {label}", flush=True)
        await asyncio.sleep(0.8)
        print(f"GO  {label}", flush=True)
        trial = await record_trial(band, array, label, cue)
        trial.save(path / f"{i:04}.npz")
        features(trial.raw[:WRITE])  # retain the raw trial for diagnosis on failure
    print(f"Saved session to {path}")


async def write_digits(band, array, reader, length):
    text = ""
    for i in range(length):
        print(f"Prepare digit {i + 1}/{length}", flush=True)
        await asyncio.sleep(0.8)
        print("GO", flush=True)
        raw, _ = await band.window(time.monotonic_ns(), WRITE_PACKETS)
        print("Relax", flush=True)
        label, _ = reader.predict(raw)
        text += label if label in DIGITS else "?"
    cue = "reverse" if "?" in text else "forward"
    print(f"Read {text}. Feedback {cue}.", flush=True)
    receipt = await array.play(cue)
    print(f"Controller edges (ms) {receipt.edges_ms}")


async def run(args):
    if args.command == "scan":
        return await scan()
    if args.command in ("write", "strings"):
        training = Session.load(args.training)
        if training.source != SOURCE:
            raise ValueError("Live recognition requires training on your band")
        reader = Reader(training)
    async with devices(getattr(args, "band", None), getattr(args, "array", None)) as (
        band,
        array,
    ):
        if args.command == "signal":
            return await signal(band)
        if args.command == "array":
            for cue in ("1", "2", "3") if args.cue == "check" else (args.cue,):
                print(f"Playing {cue}", flush=True)
                print(await array.play(cue))
        elif args.command == "study":
            await study(array, args.path, args.rounds)
        elif args.command == "capture":
            await capture(band, array, args.path, args.rounds, args.seed)
        elif args.command == "write":
            await write_digits(band, array, reader, args.length)
        elif args.command == "strings":
            from .strings import strings

            await strings(band, array, reader, args.path, args.trials, args.pairs)
