# discreet-comms

A wearable interface for quiet, low-bandwidth communication with an AI assistant. The first input goal is **microhandwriting** with a forearm surface EMG band. The **vibrotactile array** is the sole output under development.

## Start here

The prototype targets an eight-channel OYMotion gForcePro+ and a three-site, battery-powered vibration sleeve. A BLE computer reads the band, decodes paced digits or short strings with pauses and requests one response after the string. Hardware performance is unverified.

| Task | Entry point |
| --- | --- |
| Try the digit pipeline without hardware | `uv run --offline discreet-comms demo` |
| Assemble and check the array | [Build guide](docs/BUILD.md) · [Parts](hardware/bom/prototype.csv) · [Printable wiring and sleeve pattern](hardware/schematics/sleeve.pdf) |
| Check measured drive, vibration decay, EMG interference and the next string | [Hardware measurements](docs/MEASUREMENTS.md) |
| Record small digits, score a second fitting and try live feedback | [Microhandwriting guide](docs/HANDWRITING.md) |
| List all commands | `uv run --offline discreet-comms --help` |

## Binary baseline

```sh
uv run --offline discreet-comms bench --plot bench.png
```

This separate bench tests binary input. A short flex schedules a sweep from site 1 to site 3. A hold reverses it. The demo uses a synthetic signal and three virtual motors. It runs locally without Bluetooth or hardware.

![The detector accepts two synthetic flexes and ignores a spike and simulated motor pickup. Three sites pulse in opposite orders.](docs/bench.png)

See the [bench guide](docs/BENCH.md) to replay a recording, interpret the timings, or plan a hardware trial.

## Roadmap

1. **Microhandwriting.** Measure digit recognition across band fittings, then measure character errors with automatic boundaries. Keep binary and sequential input as baselines.
2. **Vibrotactile feedback.** Test whether people can distinguish the sweeps and whether feedback interferes with writing. Revisit bone conduction once the array works reliably.
3. **Wireless prototype.** Verify both BLE connections on a physical host. Measure end-to-end latency and power, then tune sleep behavior.
4. **Other input options.** Explore chording, stenography, ring IMU input and macro triggers. Subvocal sensing remains deferred.

The [overview](docs/OVERVIEW.md) and [literature notes](docs/LITERATURE.md) cover longer-term ideas. No wearable throughput or battery life has been measured yet.

## Development Environment (`otter-vnic` + Local Flashing)

- **Python:** Managed with `uv` (`Python 3.12`). Run tests offline with `uv run --offline pytest`.
- The [output node](firmware/output-node/) runs CircuitPython with onboard BLE. The EMG band keeps its factory firmware.
- Use a local workstation or wearable host with USB and BLE for installation and live testing. The remote build host lacks direct access to the board.
