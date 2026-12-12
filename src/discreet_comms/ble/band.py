"""gForcePro+ direct BLE, 8-channel 8-bit raw EMG. See docs/BUILD.md."""

import asyncio
import struct
import time
from collections import deque
from contextlib import asynccontextmanager

import numpy as np
from bleak import BleakClient

COMMAND = "f000ffe1-0451-4000-b000-000000000000"
DATA = "f000ffe2-0451-4000-b000-000000000000"
CHANNELS = 8
RATE = 1000
ROWS = 16
CONFIG = struct.pack("<HHBB", RATE, 0xFF, ROWS * CHANNELS, 8)
ENABLE = b"\x4f\x80\x00\x00\x00"
DISABLE = b"\x4f\x00\x00\x00\x00"


class Decoder:
    """One notification can contain a whole message or a countdown fragment."""

    def __init__(self):
        self.partial = bytearray()
        self.next = None

    def feed(self, data: bytes) -> bytes | None:
        if not data:
            raise ValueError("Empty band notification")
        if data[0] == 0xFF:
            if len(data) < 3 or (self.next is not None and data[1] != self.next):
                raise ValueError("Missing or reordered EMG fragment")
            self.partial.extend(data[2:])
            if len(self.partial) > 1 + CHANNELS * ROWS:
                raise ValueError("Oversized EMG packet")
            if data[1]:
                self.next = data[1] - 1
                return None
            data = bytes(self.partial)
            self.partial.clear()
            self.next = None
        elif self.next is not None:
            raise ValueError("Interrupted EMG packet")
        if len(data) != 1 + CHANNELS * ROWS or data[0] != 8:
            raise ValueError("Expected 128 bytes of raw EMG plus type 0x08")
        return bytes(data[1:])


def check_timing(arrivals: np.ndarray) -> float:
    """Detect stalls and sustained rate errors. Whole packet loss can be silent."""
    delta = np.diff(arrivals)
    if len(delta) == 0 or np.any(delta < 0) or np.max(delta) > 120_000_000:
        raise ValueError("Stalled or non-monotonic EMG stream")
    span = int(arrivals[-1]) - int(arrivals[0])
    if span <= 0:
        raise ValueError("Empty EMG timing interval")
    rate = len(delta) * ROWS * 1e9 / span
    if abs(rate - RATE) > RATE * 0.06:
        raise ValueError(f"EMG delivery {rate:.1f} Hz outside 6% tolerance")
    return rate


class Stream:
    """Retain only a few seconds of packets while the host gets a cue receipt."""

    def __init__(self):
        self.decoder = Decoder()
        self.packets = deque(maxlen=400)
        self.changed = asyncio.Event()
        self.failure = None

    def notify(self, _, data):
        if self.failure:
            return
        try:
            payload = self.decoder.feed(data)
            if payload is None:
                return
            self.packets.append((time.monotonic_ns(), payload))
        except ValueError as exc:
            self.failure = exc
        self.changed.set()

    async def window(self, start_ns: int, count: int):
        if not 2 <= count < self.packets.maxlen:
            raise ValueError("Invalid packet count")
        try:
            async with asyncio.timeout(count * ROWS / RATE + 2):
                while True:
                    if self.failure:
                        raise self.failure
                    if (
                        len(self.packets) == self.packets.maxlen
                        and self.packets[0][0] > start_ns
                    ):
                        raise ValueError("EMG capture overran the buffer")
                    # Skip one full packet after the prompt to avoid a partial window.
                    selected = [p for p in self.packets if p[0] >= start_ns][
                        1 : count + 1
                    ]
                    if len(selected) == count:
                        break
                    self.changed.clear()
                    await self.changed.wait()
        except TimeoutError as exc:
            raise ValueError("Timed out waiting for EMG packets") from exc
        stamps = np.array([t for t, _ in selected], dtype=np.int64)
        if stamps[0] - start_ns > 120_000_000:
            raise ValueError("EMG stream late at prompt")
        check_timing(stamps)
        raw = b"".join(payload for _, payload in selected)
        return np.frombuffer(raw, dtype=np.uint8).reshape(-1, CHANNELS), stamps


@asynccontextmanager
async def band_connection(address):
    async with BleakClient(address) as client:
        stream = Stream()
        replies = asyncio.Queue()
        char = client.services.get_characteristic(COMMAND)
        if char is None:
            raise ValueError("gForce command characteristic missing")
        response = "write" in char.properties

        async def send(packet):
            try:
                async with asyncio.timeout(3):
                    await client.write_gatt_char(char, packet, response=response)
                    reply = await replies.get()
            except TimeoutError as exc:
                raise ValueError(f"Band command 0x{packet[0]:02x} timed out") from exc
            if reply[:2] != bytes((0, packet[0])):
                raise ValueError(
                    f"Band rejected command 0x{packet[0]:02x}: {reply.hex()}"
                )
            return reply[2:]

        await client.start_notify(COMMAND, lambda _, b: replies.put_nowait(bytes(b)))
        await send(DISABLE)
        await send(b"\x3f" + CONFIG)
        if await send(b"\x46") != CONFIG:
            raise ValueError("Band did not confirm 1000 Hz, 8 channels, 8 bit")
        await client.start_notify(DATA, stream.notify)
        try:
            await send(ENABLE)
            # Allow the first notifications to settle before measuring delivery.
            await asyncio.sleep(0.3)
            _, stamps = await stream.window(time.monotonic_ns(), 100)
            print(
                f"Band ready. {check_timing(stamps):.1f} samples/s delivered per channel."
            )
            yield stream
        finally:
            if client.is_connected:
                async with asyncio.timeout(2):
                    await client.write_gatt_char(char, DISABLE, response=response)
