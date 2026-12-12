import asyncio
from types import SimpleNamespace

import numpy as np
import pytest

from discreet_comms import strings
from discreet_comms.ble.array import Receipt
from discreet_comms.handwriting import WRITE, Reader, Session, simulate


@pytest.fixture(scope="module")
def fixture(tmp_path_factory):
    root = tmp_path_factory.mktemp("strings")
    simulate(root / "train", 6, 1106)
    simulate(root / "held", 3, 236)
    train = Reader(Session.load(root / "train"))
    held = Session.load(root / "held")
    return train, {t.label: t.raw[:WRITE] for t in held.trials}


@pytest.mark.parametrize(
    "source,expected", [("001", "001"), ("789", "789"), ("rest", ""), ("motion", "?")]
)
def test_auto_boundaries(fixture, source, expected):
    reader, samples = fixture
    data = (
        np.concatenate([samples[c] for c in source])
        if source.isdigit()
        else np.tile(samples[source], (3, 1))
    )
    result = strings.StringReader(reader).decode(data)
    assert result.text == expected
    assert result.cue == ("forward" if source.isdigit() else "reverse")
    assert len(result.intervals) == len(expected)


def test_uneven_onsets_and_overlong_activity(fixture):
    reader, samples = fixture
    raw = np.tile(samples["rest"], (3, 1))
    raw[120:1720] = samples["1"]
    raw[2700:4300] = samples["3"]
    decoder = strings.StringReader(reader)
    assert decoder.decode(raw).text == "13"
    raw[1900:3700] = np.tile(samples["motion"], (2, 1))[:1800]
    assert "?" in decoder.decode(raw).text
    raw[:, 2] = 0
    with pytest.raises(ValueError, match="Flat or clipped"):
        decoder.decode(raw)


@pytest.mark.parametrize(
    "ref,guess,cost",
    [
        ("123", "123", 0),
        ("123", "", 3),
        ("12", "12?", 1),
        ("101", "1?1", 1),
        ("231", "23", 1),
        ("", "12", 2),
    ],
)
def test_character_error_components(ref, guess, cost):
    assert strings.distance(ref, guess) == cost


def test_unpaced_recording(fixture, monkeypatch, tmp_path):
    reader, samples = fixture
    data = np.concatenate([samples[c] for c in ("7", "8", "9", "rest")])
    events = []

    async def window(start, count):
        events.append(count)
        return data[: count * 16], start + (2 + np.arange(count)) * 16_000_000

    async def play(cue):
        events.append(cue)
        return Receipt(cue, 4_820_000_000, 5_150_000_000, (0, 80, 100, 180, 200, 280))

    async def wait(_):
        pass

    monkeypatch.setattr(strings, "time", SimpleNamespace(monotonic_ns=lambda: 0))
    monkeypatch.setattr(asyncio, "sleep", wait)
    p = tmp_path / "unpaced"
    asyncio.run(
        strings.strings(
            SimpleNamespace(window=window), SimpleNamespace(play=play), reader, p, 1
        )
    )
    assert events == [300, "forward", 350]
    with np.load(p / "0000.npz", allow_pickle=False) as out:
        assert str(out["prediction"]) == "789"
        assert len(str(out["target"])) == 3
        assert out["intervals"].shape == (3, 2)
        assert out["raw"].shape == (5600, 8)
        assert out["arrival_ns"].shape == (350,)


def test_pairs_are_balanced_for_previous_cue():
    schedule = strings.paired_prompts(10)
    assert len(schedule) == 21
    assert not schedule[-1][1]
    assert sum(cue for _, cue in schedule[0:-1:2]) == 5
    for i in range(1, 21, 2):
        assert schedule[i][0] == schedule[i + 1][0]
        assert schedule[i - 1][1] != schedule[i][1]


def test_paired_scoring_follows_previous_cue(fixture, monkeypatch, tmp_path, capsys):
    reader, samples = fixture
    data = np.concatenate([samples[c] for c in ("7", "8", "9", "rest")])
    ns = 0
    outcomes = iter(["xxx", "001", "000", "123", "223"])
    played = []

    async def window(start, count):
        nonlocal ns
        stamps = start + (np.arange(count) + 2) * 16_000_000
        ns = int(stamps[-1])
        return data[: count * 16], stamps

    async def play(cue):
        played.append(cue)
        return Receipt(cue, ns, ns + 320_000_000, (0, 80, 100, 180, 200, 280))

    async def wait(_):
        pass

    schedule = [
        ("333", True),
        ("000", False),
        ("000", False),
        ("123", True),
        ("123", False),
    ]
    monkeypatch.setattr(strings, "paired_prompts", lambda n: schedule)
    monkeypatch.setattr(
        strings.StringReader, "decode", lambda *_: strings.Result(next(outcomes), [])
    )
    monkeypatch.setattr(strings, "time", SimpleNamespace(monotonic_ns=lambda: ns))
    monkeypatch.setattr(asyncio, "sleep", wait)
    p = tmp_path / "pairs"
    asyncio.run(
        strings.strings(
            SimpleNamespace(window=window),
            SimpleNamespace(play=play),
            reader,
            p,
            None,
            2,
        )
    )
    output = capsys.readouterr().out
    assert "After feedback   2/6" in output
    assert "After silent   0/6" in output
    assert "2 strings had more errors" in output
    assert "Read " not in output
    assert played == ["forward", "forward"]
    with np.load(p / "0004.npz", allow_pickle=False) as f:
        assert str(f["previous_cue"]) == "forward"
        assert str(f["cue"]) == "silent"
        assert int(f["pair"]) == 1
