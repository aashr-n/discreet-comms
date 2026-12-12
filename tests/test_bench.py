import sys

import numpy as np
import pytest

from discreet_comms.bench import classify, demo, recording, replay
from discreet_comms.cli import main


@pytest.mark.parametrize("rate", [1000, 2000])
def test_demo_directions_and_timing(rate):
    samples = demo(rate)
    result = replay(samples, rate)
    assert [c.gesture for c in result.commands] == ["short", "hold"]
    assert result.commands == replay(128 + 0.001 * samples, rate).commands
    for command, onset, sites in zip(
        result.commands, [1400, 2400], [(1, 2, 3), (3, 2, 1)]
    ):
        burst = command.burst
        assert burst.start_ms == onset
        assert burst.decision_ms == burst.end_ms + 50
        assert tuple(p.site for p in command.pulses) == sites
        assert [p.start_ms - burst.decision_ms for p in command.pulses] == [0, 100, 200]
        assert all(p.end_ms - p.start_ms == 80 for p in command.pulses)


def test_motor_pickup_outlasts_sweep_and_next_flex_still_works():
    samples = demo()
    samples[3700:4200] *= 10  # crosses the end of the first sweep at 1.91 s
    result = replay(samples, 2000)
    assert [c.burst.start_ms for c in result.commands] == [1400, 2400]


def test_no_command_before_release_or_during_rest():
    samples = demo()
    assert not replay(samples[:3200], 2000).commands
    assert len(replay(samples[:3260], 2000).commands) == 1
    rest = np.random.default_rng(7).normal(size=20000)
    assert not replay(rest, 2000).commands


def test_gesture_boundaries():
    assert all(classify(ms) == "short" for ms in (80, 300))
    assert all(classify(ms) == "hold" for ms in (450, 1200))
    assert all(classify(ms) is None for ms in (70, 310, 440, 1210))


@pytest.mark.parametrize(
    "samples,rate",
    [
        (np.full(4000, 2048), 2000),
        (np.zeros(4000), 1000),
        (demo(), 500),
        (demo(), 1024),
        (demo()[:2000], 2000),
        (np.append(demo(), np.nan), 2000),
        (np.stack([demo(), demo()]), 2000),
    ],
)
def test_invalid_input(samples, rate):
    with pytest.raises(ValueError):
        replay(samples, rate)


@pytest.mark.parametrize(
    "csv", ["time,value\n0,1", "sample,emg\n0,1\n2,3", "sample,emg\n0,1\n0,2"]
)
def test_csv_rejects_wrong_header_or_broken_sample_clock(tmp_path, csv):
    path = tmp_path / "input.csv"
    path.write_text(csv)
    with pytest.raises(ValueError):
        recording(path)


def test_csv_cli(tmp_path, monkeypatch, capsys):
    path = tmp_path / "input.csv"
    plot = tmp_path / "trial.png"
    samples = demo()
    np.savetxt(
        path,
        np.column_stack([np.arange(len(samples)), samples]),
        header="sample,emg",
        delimiter=",",
        comments="",
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["discreet-comms", "bench", str(path), "--rate", "2000", "--plot", str(plot)],
    )
    main()
    output = capsys.readouterr().out
    assert "2 commands" in output
    assert "1 -> 2 -> 3" in output and "3 -> 2 -> 1" in output
    assert plot.read_bytes().startswith(b"\x89PNG")
