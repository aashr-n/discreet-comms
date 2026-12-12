"""Exercise the exact motor logic copied to CIRCUITPY against the BLE host."""

import asyncio
import importlib.util
import itertools
from pathlib import Path
from types import SimpleNamespace

import pytest

from discreet_comms.ble import array
from discreet_comms.haptics.sweep import sweep

FIRMWARE = Path(__file__).parents[1] / "firmware/output-node"
spec = importlib.util.spec_from_file_location(
    "array_driver", FIRMWARE / "array_driver.py"
)
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


def controller():
    return driver.Array([SimpleNamespace(value=True) for _ in range(3)])


def active(node):
    sites = [i for i, p in enumerate(node.pins, 1) if p.value]
    assert len(sites) <= 1
    return sites[0] if sites else 0


def armed():
    node = controller()
    assert not active(node)
    assert node.command(0, b"\x00F") == b"\x00\x01"
    assert node.command(1, b"\x01A") is None
    assert node.tick(2, True) is None  # held at request time
    assert not node.armed
    node.tick(5, False)
    node.tick(10, True)
    assert node.tick(70, False) == b"\x01\x00"
    return node


@pytest.mark.parametrize("op,gesture", [("F", "short"), ("R", "hold")])
def test_every_tick_matches_reference_and_receipt(op, gesture):
    node = armed()
    assert node.command(100, bytes((2, ord(op)))) is None
    for now in range(100, 381):
        reply = node.tick(now, False)
        expected = [p.site for p in sweep(gesture, 100) if p.start_ms <= now < p.end_ms]
        assert active(node) == (expected or [0])[0]
    assert array.check_reply(reply, 2, op) == (0, 80, 100, 180, 200, 280)
    assert node.command(879, b"\x03R") == b"\x03\x02"
    assert node.command(880, b"\x02R") == b"\x02\x03"  # duplicate
    node.command(881, b"\x03R")
    assert active(node) == 3


@pytest.mark.parametrize("op", ("1", "2", "3"))
def test_site(op):
    node = armed()
    node.command(110, bytes((2, ord(op))))
    assert active(node) == int(op)
    assert array.check_reply(node.tick(191, False), 2, op) == (0, 81)
    assert not active(node)


@pytest.mark.parametrize("fault", ("button", "disconnect", "late", "stop"))
def test_fault_disarms_active_outputs(fault):
    node = armed()
    node.command(100, b"\x02F")
    assert node.command(110, b"\x03R") == b"\x03\x02"
    assert active(node) == 1
    if fault == "button":
        assert node.tick(120, True) == b"\x02\x04"
    elif fault == "disconnect":
        node.reset()
    elif fault == "late":
        assert node.tick(191, False) == b"\x02\x04"
    else:
        assert node.command(120, b"\x03X") == b"\x03\x00"
    assert not active(node)
    assert node.command(1000, b"\x04F") == b"\x04\x01"


def test_timeouts_and_malformed_commands():
    node = controller()
    node.command(0, b"\x01A")
    assert node.tick(20000, False) == b"\x01\x04"
    node = armed()
    for packet in (b"", b"FFR", b"\x02?"):
        assert node.command(200, packet)[1] == driver.INVALID
    node.tick(60100, False)
    assert not node.armed and not active(node)


@pytest.mark.parametrize(
    "reply", (b"", b"\x00\x00", b"\x01\x02", b"\x01\x00", b"\x01\x00\x00\x00\xff\x00")
)
def test_host_rejects_bad_receipt(reply):
    with pytest.raises(ValueError):
        array.check_reply(reply, 1, "1")


def test_host_to_firmware_round_trip(monkeypatch):
    node = controller()
    writes = []

    class Loopback:
        is_connected = True
        now = 0

        def __init__(self, address):
            assert address == "test"

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            assert not node.armed

        async def start_notify(self, char, cb):
            assert char == array.CONTROL
            self.callback = cb

        async def write_gatt_char(self, char, data, response):
            assert char == array.CONTROL and response
            writes.append(data)
            reply = node.command(self.now, data)
            for t in range(1, 400):
                if reply:
                    break
                reply = node.tick(self.now + t, data[1:] == b"A" and 10 <= t <= 70)
            self.now += 1000
            self.callback(None, reply)

    async def run():
        async with array.array_connection("test") as vibe, vibe.armed():
            receipt = await vibe.play("reverse")
            assert receipt.edges_ms == (0, 80, 100, 180, 200, 280)
            assert receipt.sent_ns <= receipt.received_ns

    monkeypatch.setattr(array, "BleakClient", Loopback)
    times = iter((0, 300_000_000))
    monkeypatch.setattr(
        array,
        "time",
        SimpleNamespace(monotonic=lambda: 0, monotonic_ns=lambda: next(times)),
    )
    asyncio.run(run())
    assert writes == [b"\x01A", b"\x02R", b"\x00X"]


def test_circuitpython_entrypoint_on_fake_radio(monkeypatch):
    """Load the board entry point, drive its button and remove BLE mid-sweep."""
    import runpy
    import sys

    clock = SimpleNamespace(ms=0)
    radio = SimpleNamespace(connected=False, advertising=False)
    pins = {}
    replies = []
    seen = []
    heartbeats = []

    def advertise(data):
        assert data.endswith(b"DC-Vibe")
        radio.advertising = True

    radio.start_advertising = advertise

    class Pin:
        def __init__(self, name):
            pins[name] = self

        def switch_to_output(self, value):
            self.value = value

        def switch_to_input(self, pull):
            self.value = True

    class Packets:
        def __init__(self, char, buffer_size):
            assert char == array.CONTROL

        def readinto(self, packet):
            message = {12: b"\x01A", 100: b"\x02F", 1000: b"\x03R", 1051: b"\x04F"}.get(
                clock.ms
            )
            if message:
                packet[: len(message)] = message
                return len(message)
            return 0

        def write(self, data):
            assert all(not pins[p].value for p in (9, 10, 11))
            replies.append(data)

    def sleep(t):
        clock.ms += round(t * 1000)
        if clock.ms == 10:
            assert radio.advertising
            radio.connected = True
            radio.advertising = False
        pins[7].value = not 20 <= clock.ms < 80
        if clock.ms == 1030:
            radio.connected = False
        if clock.ms == 1050:
            radio.connected = True
        if clock.ms > 1070:
            raise StopIteration
        seen.append((clock.ms, [p for p in (9, 10, 11) if pins[p].value]))

    char = SimpleNamespace(
        WRITE=1, NOTIFY=2, add_to_service=lambda service, uuid, **kwargs: uuid
    )
    timer = SimpleNamespace(feed=lambda: heartbeats.append(clock.ms))
    modules = {
        "time": SimpleNamespace(sleep=sleep, monotonic_ns=lambda: clock.ms * 1_000_000),
        "_bleio": SimpleNamespace(
            adapter=radio,
            Characteristic=char,
            PacketBuffer=Packets,
            UUID=str,
            Service=str,
        ),
        "board": SimpleNamespace(D9=9, D10=10, D11=11, SWITCH=7),
        "digitalio": SimpleNamespace(DigitalInOut=Pin, Pull=SimpleNamespace(UP=1)),
        "microcontroller": SimpleNamespace(watchdog=timer),
        "watchdog": SimpleNamespace(WatchDogMode=SimpleNamespace(RESET=1)),
        "array_driver": driver,
    }
    for name, module in modules.items():
        monkeypatch.setitem(sys.modules, name, module)
    with pytest.raises(StopIteration):
        runpy.run_path(str(FIRMWARE / "code.py"))
    assert (
        timer.mode == 1 and max(b - a for a, b in itertools.pairwise(heartbeats)) <= 10
    )
    assert replies[0] == b"\x01\x00"
    assert array.check_reply(replies[1], 2, "F") == (0, 80, 100, 180, 200, 280)
    assert replies[2] == b"\x04\x01"
    assert (1001, [11]) in seen
    assert all(len(high) <= 1 for _, high in seen)
    assert all(not high for ms, high in seen if ms > 1030)
