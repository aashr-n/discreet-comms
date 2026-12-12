"""CircuitPython on Adafruit Feather nRF52840 Express. No add-on libraries."""

import time

import _bleio
import board
import digitalio
import microcontroller
import watchdog
from array_driver import Array

# The service and characteristic differ only in their 16-bit short IDs.
SERVICE = "68ec0100-325e-487c-bfae-2d1d59de5ff1"
CONTROL = "68ec0101-325e-487c-bfae-2d1d59de5ff1"
ADVERT = b"\x02\x01\x06\x08\x09DC-Vibe"
pins = [digitalio.DigitalInOut(p) for p in (board.D9, board.D10, board.D11)]
for pin in pins:
    pin.switch_to_output(value=False)
button = digitalio.DigitalInOut(board.SWITCH)
button.switch_to_input(pull=digitalio.Pull.UP)
array = Array(pins)
radio = _bleio.adapter
radio.enabled = True
radio.name = "DC-Vibe"
service = _bleio.Service(_bleio.UUID(SERVICE))
control = _bleio.Characteristic.add_to_service(
    service,
    _bleio.UUID(CONTROL),
    properties=_bleio.Characteristic.WRITE | _bleio.Characteristic.NOTIFY,
    max_length=20,
)
packets = _bleio.PacketBuffer(control, buffer_size=4)
packet = bytearray(20)
timer = microcontroller.watchdog
timer.timeout = 1.0
timer.mode = watchdog.WatchDogMode.RESET

try:
    while True:
        timer.feed()
        if not radio.connected:
            array.reset()
            while packets.readinto(packet):
                pass
            if not radio.advertising:
                radio.start_advertising(ADVERT)
            time.sleep(0.01)
            continue

        now = time.monotonic_ns() // 1000000
        reply = array.tick(now, not button.value)
        if reply:
            packets.write(reply)
        size = packets.readinto(packet)
        if size:
            reply = array.command(now, packet[:size])
            # Never block on BLE writes with a motor energized.
            if reply and not array.sites:
                packets.write(reply)
        time.sleep(0.001)
finally:
    array.reset()
