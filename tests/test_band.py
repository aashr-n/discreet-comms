import asyncio
from types import SimpleNamespace

import numpy as np
import pytest

from discreet_comms.ble import band

PAYLOAD = bytes(range(128))
PACKET = b"\x08" + PAYLOAD


def test_fragment_reassembly_and_direct_packets():
    decoder = band.Decoder()
    parts = [PACKET[i : i + 18] for i in range(0, len(PACKET), 18)]
    for n, part in zip(reversed(range(len(parts))), parts):
        assert decoder.feed(bytes((255, n)) + part) == (None if n else PAYLOAD)
    assert decoder.feed(PACKET) == PAYLOAD


@pytest.mark.parametrize(
    "bad",
    (
        b"",
        b"\xff",
        b"\x08",
        b"\x09" + PAYLOAD,
        PACKET + b"1",
        b"\xff\x01" + PACKET + b"X",
    ),
)
def test_bad_data(bad):
    with pytest.raises(ValueError):
        band.Decoder().feed(bad)


@pytest.mark.parametrize("bad", (b"\xff\x01abc", b"\xff\x03abc", PACKET))
def test_fragment_loss_is_fatal_even_between_trials(bad):
    stream = band.Stream()
    stream.notify(None, b"\xff\x03hello")
    stream.notify(None, bad)
    stream.notify(None, PACKET)
    with pytest.raises(ValueError):
        asyncio.run(stream.window(0, 2))


def test_stream_preserves_sample_order_and_packet_times(monkeypatch):
    stream = band.Stream()
    times = iter(np.arange(101) * 16_000_000)
    monkeypatch.setattr(band, "time", SimpleNamespace(monotonic_ns=lambda: next(times)))
    for i in range(101):
        stream.notify(None, b"\x08" + bytes([i]) * 128)
    data, times = asyncio.run(stream.window(0, 100))
    assert data.shape == (1600, 8)
    assert np.all(data[:16] == 1) and np.all(data[-16:] == 100)
    assert band.check_timing(times) == 1000


@pytest.mark.parametrize("times", ([0, 0], [0, 16, 15], [0, 16, 200], [0, 20, 40]))
def test_detect_stream_problem(times):
    with pytest.raises(ValueError):
        band.check_timing(np.array(times) * 1_000_000)


@pytest.mark.parametrize("bad_readback", (True, False))
def test_configuration_readback_and_disable(monkeypatch, bad_readback):
    writes = []
    char = SimpleNamespace(properties=["write-without-response"])
    config = bytes.fromhex("e8 03 ff 00 80 08")

    class Fake:
        is_connected = True
        services = SimpleNamespace(get_characteristic=lambda _: char)

        def __init__(self, address):
            self.callbacks = {}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        async def start_notify(self, uuid, cb):
            self.callbacks[uuid] = cb

        async def write_gatt_char(self, c, data, response):
            assert c is char and not response
            writes.append(data)
            payload = b""
            if data == b"\x46":
                payload = b"bad" if bad_readback else config
            self.callbacks[band.COMMAND](None, b"\0" + data[:1] + payload)
            if data == band.ENABLE:
                assert band.DATA in self.callbacks

    async def window(*_):
        return None, np.arange(100) * 16_000_000

    async def run():
        async with band.band_connection("band"):
            assert not bad_readback
            raise RuntimeError("interrupt")

    monkeypatch.setattr(band, "BleakClient", Fake)
    monkeypatch.setattr(band.Stream, "window", window)
    with pytest.raises(ValueError if bad_readback else RuntimeError):
        asyncio.run(run())
    assert writes[:3] == [band.DISABLE, b"\x3f" + config, b"\x46"]
    assert writes[3:] == ([] if bad_readback else [band.ENABLE, band.DISABLE])
