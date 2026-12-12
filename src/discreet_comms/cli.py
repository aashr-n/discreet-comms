"""EMG and vibrotactile array experiments."""

import argparse
import asyncio
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from bleak.exc import BleakError

from .bench import DEMO_RATE, demo, recording, replay


def positive(value: str) -> int:
    if int(value) < 1:
        raise argparse.ArgumentTypeError("must be positive")
    return int(value)


def handwriting(args):
    from .handwriting import Session, report, simulate

    if args.command == "demo":
        import numpy as np

        from .handwriting import WRITE, Reader
        from .strings import StringReader

        with TemporaryDirectory() as tmp:
            train, test = Path(tmp) / "train", Path(tmp) / "test"
            simulate(train, 5, 12)
            simulate(test, 2, 23)
            fitted, held_out = Session.load(train), Session.load(test)
            print(report(fitted, held_out))
            by_label = {t.label: t.raw[:WRITE] for t in held_out.trials}
            samples = np.concatenate([by_label[c] for c in "407"])
            result = StringReader(Reader(fitted)).decode(samples)
            print(
                f"Synthetic string 407 | read {result.text!r} | virtual cue {result.cue}"
            )
    else:
        print(report(Session.load(args.training), Session.load(args.test)))


def main() -> None:
    parser = argparse.ArgumentParser(prog="discreet-comms")
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("demo", help="run an offline synthetic digit experiment")
    commands.add_parser("scan", help="show nearby BLE names and addresses")
    signal = commands.add_parser(
        "signal", help="compare quiet and active EMG on all channels"
    )
    cues = ("forward", "reverse", "1", "2", "3")
    array = commands.add_parser("array", help="play a sweep or check individual sites")
    array.add_argument("cue", choices=("check", *cues))
    trace = commands.add_parser(
        "trace", help="check GPIO timing, supply and vibration in a scope CSV"
    )
    trace.add_argument("cue", choices=cues)
    trace.add_argument("csv", type=Path)
    study = commands.add_parser("study", help="test blinded sweep identification")
    study.add_argument("path", type=Path, help="new JSONL file")
    study.add_argument(
        "--rounds", type=positive, default=10, help="sweeps per direction"
    )
    coupling = commands.add_parser(
        "coupling",
        help="measure resting EMG during vibration or replay a coupling directory",
    )
    coupling.add_argument("path", type=Path, help="trial directory")
    coupling.add_argument("--band", help="gForcePro+ BLE address (live only)")
    coupling.add_argument("--array", help="DC-Vibe BLE address (live only)")
    coupling.add_argument(
        "--rounds", type=positive, help="six trials per round, default 5"
    )
    coupling.add_argument("--plot", type=Path, help="save channel changes to a PNG")
    capture = commands.add_parser("capture", help="save labeled raw handwriting trials")
    capture.add_argument("path", type=Path, help="new session directory")
    capture.add_argument("--rounds", type=positive, default=6, help="trials per class")
    capture.add_argument("--seed", type=int, default=secrets.randbits(32))
    score = commands.add_parser("score", help="score a separate held-out session")
    write = commands.add_parser(
        "write", help="read a paced digit string and acknowledge it"
    )
    write.add_argument("--length", type=positive, choices=range(1, 21), default=1)
    strings = commands.add_parser(
        "strings", help="record strings with automatic digit boundaries"
    )
    for cmd in (score, write, strings):
        cmd.add_argument("training", type=Path)
    strings.add_argument("path", type=Path, help="new directory for raw string trials")
    mode = strings.add_mutually_exclusive_group()
    mode.add_argument(
        "--trials",
        type=positive,
        help="prompt three-digit strings and score character errors",
    )
    mode.add_argument(
        "--pairs", type=positive, help="compare strings following silence and feedback"
    )
    score.add_argument("test", type=Path)
    for cmd in (signal, capture, write, strings):
        cmd.add_argument("--band", required=True, help="gForcePro+ BLE address")
    for cmd in (array, study, capture, write, strings):
        cmd.add_argument(
            "--array", required=cmd is not capture, help="DC-Vibe BLE address"
        )
    bench = commands.add_parser("bench", help="replay EMG into a virtual array")
    bench.add_argument(
        "csv", nargs="?", type=Path, help="sample,emg CSV (default: synthetic demo)"
    )
    bench.add_argument(
        "--rate", type=int, help="recording sample rate in Hz (required for CSV)"
    )
    bench.add_argument("--plot", type=Path, help="write a PNG timeline")

    args = parser.parse_args()
    if args.command != "bench":
        try:
            if args.command in ("demo", "score"):
                handwriting(args)
            elif args.command == "trace":
                from .haptics.trace import analyze

                print(analyze(args.csv, args.cue).report())
            elif args.command == "coupling":
                from .coupling import collect, compare

                if (args.band is None) != (args.array is None):
                    coupling.error(
                        "supply both BLE addresses to collect, or neither for replay"
                    )
                if args.plot and args.plot.suffix.lower() != ".png":
                    coupling.error("--plot requires a .png filename")
                if args.band is not None:
                    asyncio.run(
                        collect(args.path, args.rounds or 5, args.band, args.array)
                    )
                elif args.rounds:
                    coupling.error("--rounds is only used for live collection")
                result = compare(args.path)
                print(result.report())
                if args.plot:
                    result.plot(args.plot)
            else:
                from .experiment import run

                asyncio.run(run(args))
        except (BleakError, OSError, ValueError, KeyError, BadZipFile, EOFError) as exc:
            parser.error(str(exc) or type(exc).__name__)
        except KeyboardInterrupt:
            parser.exit(130, "Interrupted\n")
        return
    if (args.csv is None) != (args.rate is None):
        bench.error("supply a CSV and --rate together, or neither for the demo")
    if args.plot and args.plot.suffix.lower() != ".png":
        bench.error("--plot requires a .png filename")

    try:
        if args.csv is None:
            source = "Synthetic demo"
            result = replay(demo(), DEMO_RATE)
        else:
            source = "CSV replay"
            result = replay(recording(args.csv), args.rate)
        print(f"{source}  |  {len(result.commands)} commands  |  virtual array")
        for command in result.commands:
            burst = command.burst
            path = " -> ".join(str(p.site) for p in command.pulses)
            print(
                f"{burst.decision_ms:5d} ms   {command.gesture:5s}   "
                f"{burst.duration_ms:4d} ms active   {path}"
            )
        if args.plot:
            from .timeline import plot

            plot(result, args.plot, synthetic=args.csv is None)
    except (OSError, ValueError) as exc:
        bench.error(str(exc))
