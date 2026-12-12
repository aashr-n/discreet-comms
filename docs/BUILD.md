# Build the EMG band and three-site sleeve

**Prototype status.** The host software, controller state machine and synthetic sessions run in tests. Physical assembly, firmware execution on the Feather, EMG quality and human performance are unverified. Use the checks below to gather those measurements. No parts have been ordered.

- [Parts list](../hardware/bom/prototype.csv) · [Wiring netlist](../hardware/schematics/prototype.csv) · [Print the A4 wiring sheet and pocket template](../hardware/schematics/sleeve.pdf)
- [Feather firmware](../firmware/output-node/) · [Recording and recognition guide](HANDWRITING.md)

## Architecture

A BLE computer connects to two independent peripherals. The writing arm carries an unmodified [OYMotion gForcePro+](https://www.oymotion.com/en/product32/149). It provides eight differential channels and supports raw 8-bit EMG up to 1000 Hz. This build asks for 1000 Hz. The gForce200 lacks the required raw stream. Keep the band unplugged during use and follow the [manufacturer's wear and charging instructions](https://oymotion.github.io/en/gForce/gForcePro/gForcePro/).

The other forearm carries a line of three motors and a separate controller. There is no wire, shared supply or common ground between the two wearables. The host classifies writing and chooses a response. The Feather times the entire response locally so radio jitter does not set the spacing between motors.

The commercial EMG front end avoids designing body-contact electronics before we know which movements are decodable. Three assembled MOSFET boards keep the driver accessible for changing motors, pitch or wiring. A custom carrier is worth revisiting if the measurements support this arrangement and the harness is too bulky.

## Source one prototype

Confirm the band first. [OYMotion lists the gForcePro+ and its sales contact](https://www.oymotion.com/en/product32/149). I could not verify a public unit price. Ask for a one-unit quote, delivery time, fit range and firmware revision. Confirm that this revision allows direct BLE raw EMG with an ordinary computer adapter, eight channels at 1000 Hz in 8-bit mode, and configuration readback. The supplied dongle and vendor app are outside this host implementation. The [Python SDK](https://github.com/oymotion/gForceSDKPython/blob/master/gforce.py) is the protocol reference.

The following US list prices were checked on 2026-12-12. The **$54.84** subtotal covers the sleeve electronics only. It excludes the band, host, cabling, enclosure, fabric, instruments, taxes and shipping. Check delivered cost before ordering. The switch listing includes a separate marketplace shipping fee, so a locally stocked equivalent can save money.

| Reference | Selected item | Quantity | Unit USD | Line USD |
| --- | --- | ---: | ---: | ---: |
| U1 | [Feather nRF52840 Express](https://www.adafruit.com/product/4062) | 1 | 24.95 | 24.95 |
| U2–U4 | [MOSFET driver](https://www.adafruit.com/product/5648) | 3 | 3.95 | 11.85 |
| M1–M3 | [Mini motor disc](https://www.adafruit.com/product/1201) | 3 | 1.95 | 5.85 |
| B1 | [Protected 500 mAh battery](https://www.adafruit.com/product/1578) | 1 | 7.95 | 7.95 |
| S1 | [NKK on-off toggle](https://www.digikey.com/en/products/detail/nkk-switches/M2011SS1W01-CUL/27520000) | 1 | 3.58 | 3.58 |
| R1–R3 | [47 kΩ axial resistor](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/CF14JT47K0/CF14JT47K0CT-ND/1830391) | 3 | 0.10 | 0.30 |
| C1 | [100 µF radial capacitor](https://www.digikey.com/en/products/detail/panasonic-industry/ECE-A1AKS101I/16637758) | 1 | 0.36 | 0.36 |

## Assemble the array

[![A4 wiring sheet and pocket pattern](../hardware/schematics/sleeve.png)](../hardware/schematics/sleeve.pdf)

1. Work unpowered. Use the [Feather nRF52840 Express pinout](https://learn.adafruit.com/introducing-the-adafruit-nrf52840-feather/pinouts). Place C1 between **3V** and **GND**, with its negative lead to ground. Route 3V through the normally open or switched-off latching S1 to the motor supply VM. Keep S1 accessible. It cuts motor power while leaving BLE powered.
2. Use the solder pads on each [Adafruit 5648 driver](https://learn.adafruit.com/adafruit-mosfet-driver/pinouts). Each receives VM at V+ and Feather ground at GND. Each In has its own 47 kΩ resistor to GND for a defined state during reset. The [driver includes a flyback diode](https://www.adafruit.com/product/5648).
3. Wire each [Adafruit 1201 motor](https://www.adafruit.com/product/1201) red lead to the driver's + terminal and blue lead to its switched − terminal. Keep each pair together. Never connect a motor directly to a GPIO. Use the regulated 3.3 V rail only. The vendor rates the motor for 2.5–3.8 V and reports 60 mA running at 3 V. Startup current, supply sag and electrical noise still need measurement.
4. Check continuity against the netlist, including switch isolation and capacitor polarity. Insulate joints and strain-relieve cables. Keep wires and electronics clear of the antenna. Use the [protected Adafruit 1578 battery](https://www.adafruit.com/product/1578) with matched connector polarity. Use USB for programming on the bench with the battery disconnected. Disconnect USB before attaching the battery for wearable trials. Charge off-body following the manufacturer's guidance.
5. Print the PDF at 100% and measure the 50 mm reference bar. Transfer the three centres to a fabric carrier. The 60 mm pitch is an initial experiment. Sew separate pockets loosely enough to remove the discs, cover the metal with fabric and secure each lead to the fabric before routing it to the controller. Keep electronics and cell enclosed away from bending and pressure. Use a removable sleeve and stop if anything heats up, hurts or irritates skin.

| Site | Feather output | Driver input | Pulldown | Motor position |
| --- | --- | --- | --- | --- |
| 1 | D9 | U2 In | R1 | M1 near wrist |
| 2 | D10 | U3 In | R2 | M2 middle |
| 3 | D11 | U4 In | R3 | M3 near elbow |

## Install the controller and host

Install the stable [CircuitPython build for Feather nRF52840 Express](https://circuitpython.org/board/feather_nrf52840_express/) using the linked board instructions. With S1 open, copy [array_driver.py](../firmware/output-node/array_driver.py) and then [code.py](../firmware/output-node/code.py) to the root of CIRCUITPY. Back up any existing program first. No additional library bundle is required. Reset the Feather. Look for **DC-Vibe**. The band retains its factory firmware.

Use a computer with BLE, Python 3.12 and uv. From the repository root run the following commands. An uncached computer needs one connected `uv sync --frozen` first. The development workspace already has the dependencies.

```sh
uv run --offline discreet-comms scan
export ARRAY='replace with DC-Vibe address or OS UUID'
export BAND='replace with gForcePro+ address or OS UUID'
```

Scan on the computer that will perform the trials. Close other clients using the band. A remote build host may lack a radio or permission to access Bluetooth.

## Verify before wear

Use the [measurement guide](MEASUREMENTS.md) for scope CSV checks, a resting EMG comparison and paired handwriting trials.

1. **Motors disconnected, S1 open.** Power up and verify that VM is off. Run the check below with a logic analyzer on D9, D10 and D11 sharing Feather ground. When the CLI requests arming, press and release the Feather's **user/DFU switch** within 20 s. Each pin should pulse once, in order. Only one may be high. On startup or when idle all three must be low.
2. **Motors disconnected, S1 closed.** Verify VM at each driver. It must remain within the motor and driver ratings. Check the in-order and reverse commands below. Confirm edges against the receipt. Repeat while interrupting BLE and separately pressing the user switch. Check that the pins return low and remain low until a fresh arm. The physical cutoff is independent of BLE.
3. **Motors attached on the bench.** Power down to wire them. Run the individual site check first, then both sweeps. Measure startup current, minimum rail voltage and each actual vibration onset and decay with a contact microphone or accelerometer. Verify S1 stops the motors. A valid receipt only reports firmware transitions. It cannot detect an open switch, stalled motor or vibration spilling into the next site. Stop if there are resets, heat, unexpected motion, simultaneous drive or rail excursions.
4. **Sleeve alone.** Once bench checks pass, use battery power, conceal visual cues and avoid using sound to infer direction. Learn both directions, then run the randomized study. The log records direction, response and controller edge times without showing the answer before each response. Default is ten each way. Count unsure as incorrect. A proposed first target is at least 18/20 on two separate runs. If direction is unclear, measure mechanical overlap before changing timing or spacing.
5. **Band alone, then both.** Follow [the handwriting protocol](HANDWRITING.md). Keep cues on the other arm initially. Record the band fit, motor pitch and whether any vibration is audible alongside the results.

```sh
uv run --offline discreet-comms array check --array "$ARRAY"
uv run --offline discreet-comms array forward --array "$ARRAY"
uv run --offline discreet-comms array reverse --array "$ARRAY"
uv run --offline discreet-comms study recordings/direction-01.jsonl --array "$ARRAY"
```

Each command starts a new connection. The active connection must be locally armed. The user switch disarms on a subsequent press. A disconnect, idle time of 60 s or a transition more than 10 ms late disarms the controller. Firmware requests a [one-second reset watchdog](https://docs.circuitpython.org/en/latest/shared-bindings/watchdog/index.html). This prototype uses an open GATT characteristic and physical arming, without authenticated BLE pairing. Use it in a controlled environment and keep S1 open outside tests.

## Protocol for debugging

The controller uses [CircuitPython's native BLE interface](https://docs.circuitpython.org/en/latest/shared-bindings/_bleio/index.html). Service `68ec0100-325e-487c-bfae-2d1d59de5ff1` contains write/notify characteristic `68ec0101-325e-487c-bfae-2d1d59de5ff1`. Subscribe before writing. Allow one outstanding request. A request is a sequence byte and one ASCII opcode. A arms, X stops, 1–3 pulse a single site, F sweeps 1→3 and R sweeps 3→1. There is no arbitrary duration command.

A reply echoes the sequence, then status (0 complete, 1 locked, 2 busy, 3 invalid, 4 aborted). Successful motor replies append successive on/off times in ms from command execution as little-endian unsigned 16-bit values. A nominal sweep has edges at 0, 80, 100, 180, 200 and 280 ms. The firmware enforces 500 ms cooldown after completion. A timeout terminates the attempt without replaying it.

Regenerate the wiring sheet with `uv run --offline python scripts/build_sheet.py`.
