import asyncio
import json
from collections import Counter
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from discreet_comms import experiment
from discreet_comms.ble.array import Receipt
from discreet_comms.handwriting import (
    LABELS,
    SOURCE,
    WRITE,
    Reader,
    Session,
    Trial,
    features,
    prompts,
    report,
    simulate,
)


def test_balance_and_randomization():
    schedule = list(prompts(4, 1, True))
    assert schedule != list(prompts(4, 2, True))
    assert all(cue == "silent" for _, cue in prompts(4, 1, False))
    for label in LABELS:
        assert Counter(c for l, c in schedule if l == label) == {
            "silent": 2,
            "reverse": 1,
            "forward": 1,
        }
    for i in range(0, 48, 12):
        assert {l for l, _ in schedule[i : i + 12]} == set(LABELS)


def test_cross_session_reader_and_controls(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    simulate(a, 5, 12)
    simulate(b, 2, 23)
    training = Session.load(a)
    test = Session.load(b)
    reader = Reader(training)
    assert reader.evaluate(test).shape == (12, 13)
    output = report(training, test)
    assert "Digits correct 20/20" in output
    assert "False digits during motion 0/2" in output
    assert "False digits during rest 0/2" in output
    assert "Synthetic patterns only" in output
    with pytest.raises(ValueError, match="distinct"):
        reader.evaluate(Session.load(a))
    with pytest.raises(ValueError, match="same source"):
        reader.evaluate(replace(test, source=SOURCE))
    baseline = reader.evaluate(test)
    for t in test.trials:
        t.raw[WRITE:] = 255
    np.testing.assert_array_equal(baseline, reader.evaluate(test))


def test_reject_invalid_hardware_session(tmp_path):
    p = tmp_path / "session"
    Session.create(p, SOURCE, 2, 5, False)
    with pytest.raises(ValueError, match="Incomplete"):
        Session.load(p)
    with pytest.raises(FileExistsError):
        simulate(p, 2, 3)


def test_reject_bad_signal_and_overlapping_feedback(tmp_path):
    simulate(tmp_path / "sim", 1, 5)
    t = Trial.load(tmp_path / "sim/0000.npz")
    with pytest.raises(ValueError, match="post-writing"):
        replace(t, receipt=replace(t.receipt, sent_ns=t.prompt_ns)).check()
    raw = t.raw[:WRITE].copy()
    raw[:, 0] = 120
    with pytest.raises(ValueError, match="Flat"):
        features(raw)
    raw[:500, 0] = 255
    with pytest.raises(ValueError, match="Clipped"):
        features(raw)


async def no_wait(_):
    pass


def test_full_paced_capture_and_write(monkeypatch, tmp_path, capsys):
    class Clock:
        ns = 0

        @classmethod
        def monotonic_ns(cls):
            return cls.ns

    class FakeStream:
        async def window(self, start, count):
            stamps = start + (np.arange(count) + 2) * 16_000_000
            Clock.ns = int(stamps[-1])
            data = np.random.default_rng(start).integers(
                110, 140, (count * 16, 8), dtype=np.uint8
            )
            return data, stamps

    calls = []

    class FakeArray:
        async def play(self, cue):
            calls.append(cue)
            start = Clock.ns
            Clock.ns += 350_000_000
            return Receipt(cue, start, Clock.ns, (0, 80, 100, 180, 200, 280))

    monkeypatch.setattr(experiment, "time", Clock)
    monkeypatch.setattr(experiment, "asyncio", SimpleNamespace(sleep=no_wait))
    path = tmp_path / "session"
    asyncio.run(experiment.capture(FakeStream(), FakeArray(), path, 2, 345))
    session = Session.load(path)
    assert len(session.trials) == 24 and Counter(calls) == {"forward": 6, "reverse": 6}
    assert all(t.raw.shape == (2400, 8) for t in session.trials)
    assert all(
        a.arrivals[-1] <= b.prompt_ns
        for a, b in zip(session.trials, session.trials[1:])
    )
    for prediction, expected in (("273", "forward"), ("2?3", "reverse")):
        chars = iter(prediction)
        reader = SimpleNamespace(predict=lambda _, chars=chars: (next(chars), 0.5))
        calls.clear()
        asyncio.run(experiment.write_digits(FakeStream(), FakeArray(), reader, 3))
        assert calls == [expected]
        assert f"Read {prediction}" in capsys.readouterr().out


def test_blind_study_log(monkeypatch, tmp_path, capsys):
    async def play(cue):
        return Receipt(cue, 10, 20, ())

    answers = iter(["invalid", "?", "f"])

    def answer(_):
        assert "forward" not in capsys.readouterr().out
        return next(answers)

    monkeypatch.setattr("builtins.input", answer)
    monkeypatch.setattr(asyncio, "sleep", no_wait)
    target = tmp_path / "sweeps.jsonl"
    asyncio.run(experiment.study(SimpleNamespace(play=play), target, 1))
    rows = [json.loads(s) for s in target.read_text().splitlines()]
    assert [r["response"] for r in rows] == ["unsure", "forward"]
    assert {r["cue"] for r in rows} == {"forward", "reverse"}


def test_signal_qa(monkeypatch, capsys):
    async def window(_, count):
        return np.random.default_rng(9).integers(
            110, 140, (count * 16, 8), dtype=np.uint8
        ), np.arange(count) * 16_000_000

    monkeypatch.setattr(asyncio, "sleep", no_wait)
    asyncio.run(experiment.signal(SimpleNamespace(window=window)))
    output = capsys.readouterr().out
    assert output.count("1000.0 Hz") == 2 and output.count("CH7") == 2
    assert "[1. 1. 1. 1. 1. 1. 1. 1.]" in output
