"""Simulate both GATT links, without mocking capture, packet decoding or disk IO."""

import asyncio
import json
import struct
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from discreet_comms import coupling, experiment
from discreet_comms.ble import array, band
from discreet_comms.handwriting import Trial

BAND = SimpleNamespace(address="AA:BB")
ARRAY = SimpleNamespace(address="CC:DD")


@pytest.mark.parametrize(
    "inputs", [("", "CC:DD"), ("AA:BB", "aa:bb"), ("AA:BB", "00:00")]
)
def test_missing_device_never_connects(inputs, monkeypatch):
    async def discover(**kwargs):
        return [BAND, ARRAY]

    async def run():
        async with experiment.devices(*inputs):
            pytest.fail("Unexpected connection")

    monkeypatch.setattr(experiment.BleakScanner, "discover", discover)
    monkeypatch.setattr(
        experiment, "array_connection", lambda _: pytest.fail("Array opened")
    )
    with pytest.raises(ValueError):
        asyncio.run(run())


@pytest.fixture
def dual(monkeypatch):
    calls = []
    rng = np.random.default_rng(42)

    async def discover(**kwargs):
        calls.append("scan")
        return [BAND, ARRAY]

    class Clock:
        ns = 1_000_000
        streaming = False
        pickup_until = 0
        packet_cb = None

        def monotonic(self):
            return self.ns / 1e9

        def monotonic_ns(self):
            self.ns += 1000
            return self.ns

        def step(self):
            if not self.streaming:
                return
            self.ns += 16_000_000
            samples = rng.integers(125, 132, (16, 8), dtype=np.uint8)
            if self.ns < self.pickup_until:
                samples[:, 5] = np.tile([97, 97, 159, 159], 4)
            payload = b"\x08" + samples.tobytes()
            self.packet_cb(None, b"\xff\x01" + payload[:70])
            self.packet_cb(None, b"\xff\x00" + payload[70:])
            asyncio.get_running_loop().call_soon(self.step)

    clock = Clock()

    class Link:
        services = SimpleNamespace(
            get_characteristic=lambda _: SimpleNamespace(properties=["write"])
        )
        is_connected = True

        def __init__(self, device):
            assert device is BAND or device is ARRAY
            self.device = device
            self.cb = {}

        async def __aenter__(self):
            calls.append("open " + self.device.address)
            return self

        async def __aexit__(self, *args):
            calls.append("close " + self.device.address)

        async def start_notify(self, uuid, cb):
            self.cb[uuid] = cb

        async def write_gatt_char(self, char, data, response):
            assert response
            if self.device is BAND:
                if data == band.ENABLE:
                    calls.append("stream")
                    clock.packet_cb = self.cb[band.DATA]
                    clock.streaming = True
                    clock.step()
                if data == band.DISABLE:
                    clock.streaming = False
                answer = band.CONFIG if data == b"\x46" else b""
                self.cb[band.COMMAND](None, b"\0" + data[:1] + answer)
                return
            seq, op = data
            calls.append(chr(op))
            edges = ()
            if chr(op) in "FR123":
                assert clock.streaming
                if chr(op) == "2":
                    clock.pickup_until = clock.ns + 160_000_000
                edges = (0, 80) if chr(op) in "123" else (0, 80, 100, 180, 200, 280)
                end = clock.ns + (edges[-1] + 12) * 1_000_000
                while clock.ns < end:
                    await sleep(0)
            self.cb[array.CONTROL](
                None, bytes((seq, 0)) + struct.pack(f"<{len(edges)}H", *edges)
            )

    async def sleep(seconds):
        end = clock.ns + seconds * 1e9
        await asyncio.sleep(0)
        while clock.ns < end:
            await asyncio.sleep(0)

    fake_asyncio = SimpleNamespace(
        Queue=asyncio.Queue, Event=asyncio.Event, sleep=sleep, timeout=asyncio.timeout
    )
    for module in (band, array, experiment):
        monkeypatch.setattr(module, "time", clock)
    for module in (band, array, coupling):
        monkeypatch.setattr(module, "asyncio", fake_asyncio)
    monkeypatch.setattr(experiment.BleakScanner, "discover", discover)
    monkeypatch.setattr(band, "BleakClient", Link)
    monkeypatch.setattr(array, "BleakClient", Link)
    return calls


def test_complete_dual_capture(tmp_path, dual):
    path = tmp_path / "dual"
    asyncio.run(coupling.collect(path, 3, "aa:bb", "cc:dd"))
    assert dual[:5] == ["scan", "open CC:DD", "open AA:BB", "stream", "A"]
    assert dual[-3:] == ["X", "close AA:BB", "close CC:DD"]
    assert sorted(dual[5:-3]) == sorted("123FR" * 3)
    comparison = coupling.compare(path)
    assert comparison.relative_power.shape == (3, 6, 20, 8)
    early = np.median(comparison.differences(0, 400), axis=0)
    assert early[2, 5] > 15
    early[2, 5] = 0
    assert np.max(np.abs(early)) < 2
    assert np.max(np.abs(np.median(comparison.differences(480, 760), axis=0))) < 2
    assert "rounds 3" in comparison.report()
    comparison.plot(path / "plot.png")
    assert (path / "plot.png").read_bytes()[:4] == b"\x89PNG"
    with pytest.raises(ValueError, match="new coupling"):
        asyncio.run(coupling.collect(path, 1, "aa:bb", "cc:dd"))
    manifest = path / "coupling.json"
    meta = json.loads(manifest.read_text())
    meta["order"][0].pop()
    manifest.write_text(json.dumps(meta))
    with pytest.raises(ValueError, match="unbalanced"):
        coupling.compare(path)


def test_reject_faults(tmp_path, dual):
    path = tmp_path / "session"
    asyncio.run(coupling.collect(path, 1, "aa:bb", "cc:dd"))
    trials = [Trial.load(p) for p in path.glob("*.npz")]
    trial = next(t for t in trials if t.receipt.cue == "forward")
    r = trial.receipt
    with pytest.raises(ValueError, match="predates"):
        replace(trial, receipt=replace(r, received_ns=r.sent_ns)).check()
    with pytest.raises(ValueError, match="too late"):
        coupling.levels(
            replace(trial, receipt=replace(r, received_ns=r.sent_ns + 500_000_000))
        )
    with pytest.raises(ValueError, match="tolerance"):
        replace(trial, receipt=replace(r, edges_ms=(0, 80, 100, 198, 200, 280))).check()
    trial.raw[1600:, 2] = 124
    with pytest.raises(ValueError, match="Flat"):
        coupling.levels(trial)


def test_cancel_in_flight_stops_before_band_teardown(dual):
    async def run():
        async with experiment.devices("aa:bb", "cc:dd") as (_, vibe):
            play = asyncio.create_task(vibe.play("forward"))
            while "F" not in dual:
                await asyncio.sleep(0)
            play.cancel()
            await play

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(run())
    assert dual[-4:] == ["F", "X", "close AA:BB", "close CC:DD"]
