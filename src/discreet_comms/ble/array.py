"""Host side of the DC-Vibe BLE service. Never retry a motor command."""

import asyncio
import struct
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass

from bleak import BleakClient
from bleak.exc import BleakError

from ..haptics.sweep import sweep

CONTROL = "68ec0101-325e-487c-bfae-2d1d59de5ff1"
ERRORS = {1: "disarmed", 2: "busy", 3: "invalid request", 4: "aborted"}
PATTERNS = {"forward": "F", "reverse": "R", "1": "1", "2": "2", "3": "3"}


@dataclass(frozen=True)
class Receipt:
    cue: str
    sent_ns: int
    received_ns: int
    edges_ms: tuple[int, ...]

    def validate(self):
        if self.cue == "silent":
            if self.edges_ms or self.received_ns != self.sent_ns:
                raise ValueError("Unexpected activity on a silent trial")
            return
        if self.cue not in PATTERNS:
            raise ValueError("Unknown cue")
        check_edges(PATTERNS[self.cue], self.edges_ms)
        # The controller rounds to ms. A completion cannot arrive before
        # the final transition even if both BLE transactions were instant.
        if self.received_ns - self.sent_ns < (self.edges_ms[-1] - 1) * 1_000_000:
            raise ValueError("Array receipt predates the last motor edge")


def check_edges(op: str, edges: tuple[int, ...]):
    expected = ()
    if op in ("F", "R"):
        pulses = sweep("short" if op == "F" else "hold", 0)
        expected = tuple(t for p in pulses for t in (p.start_ms, p.end_ms))
    elif op in ("1", "2", "3"):
        expected = (0, 80)
    if len(edges) != len(expected):
        raise ValueError("Unexpected edge count from array")
    if any(not 0 <= t - due <= 10 for t, due in zip(edges, expected)):
        raise ValueError("Array pulse timing outside tolerance")


def check_reply(reply: bytes, sequence: int, op: str) -> tuple[int, ...]:
    if len(reply) < 2 or reply[0] != sequence:
        raise ValueError("Unexpected array reply or sequence number")
    if reply[1]:
        raise ValueError(f"Array {ERRORS.get(reply[1], 'error')}")
    if len(reply) % 2:
        raise ValueError("Unexpected edge count from array")
    edges = struct.unpack(f"<{(len(reply) - 2) // 2}H", reply[2:])
    check_edges(op, edges)
    return edges


class Vibe:
    def __init__(self, client: BleakClient):
        self.client = client
        self.replies = asyncio.Queue(maxsize=4)
        self.sequence = 0
        self.ready = 0.0

    def notify(self, _, data):
        if not self.replies.full():
            self.replies.put_nowait(bytes(data))

    @asynccontextmanager
    async def armed(self):
        print("Press and release SW on the Feather within 20 s to arm.", flush=True)
        try:
            await self.exchange("A")
            yield
        finally:
            if self.client.is_connected:
                # Stop first, even on cancellation while a motor is active.
                try:
                    async with asyncio.timeout(1):
                        await self.client.write_gatt_char(
                            CONTROL, b"\x00X", response=True
                        )
                except (OSError, BleakError):
                    pass

    async def exchange(self, op: str) -> tuple[int, ...]:
        self.sequence = (self.sequence + 1) % 256
        try:
            async with asyncio.timeout(22 if op == "A" else 2):
                await self.client.write_gatt_char(
                    CONTROL, bytes((self.sequence, ord(op))), response=True
                )
                reply = await self.replies.get()
        except TimeoutError as exc:
            raise ValueError("Array response timed out. Check SW and BLE.") from exc
        return check_reply(reply, self.sequence, op)

    async def play(self, cue: str) -> Receipt:
        await asyncio.sleep(max(0.0, self.ready - time.monotonic()))
        sent = time.monotonic_ns()
        edges = await self.exchange(PATTERNS[cue])
        self.ready = time.monotonic() + 0.55
        receipt = Receipt(cue, sent, time.monotonic_ns(), edges)
        receipt.validate()
        return receipt


@asynccontextmanager
async def array_connection(address):
    async with BleakClient(address) as client:
        array = Vibe(client)
        await client.start_notify(CONTROL, array.notify)
        yield array
