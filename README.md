# discreet-comms

Wireless, low-profile human–AI discrete I/O system combining neuromuscular/inertial input, vibrotactile + bone-conduction output, aggressive low-power sleep modes, and semantic/chording compression.

## Architecture Overview

### Priority Roadmap
1. **Phase 1 — Core Low-Latency Bench Loop:** Inertial ring (tap/macro triggers) + single-channel surface EMG (binary/sequential pulses) + BLE GATT link + vibrotactile array prototype.
2. **Phase 2 — High-Efficiency Input & Audio:** Multi-channel EMG / chording & stenography (~60–100+ WPM ceiling), micro-handwriting decoder, bone-conduction transducer output (with aggressive power gating), and semantic codebook / telegraphic / asymmetric AI expansion.
3. **Phase 3 — Miniaturization & Power Budget:** Coin-cell / micro-LiPo optimization targeting 4–12 hrs active use via BLE connection-interval tuning and MCU deep sleep.
4. **Phase 4 (Deprioritized / Backlog) — Sub-Vocal Sensors:** Throat/collar neuromuscular sensing. Intentionally deferred until Phases 1–3 are solid due to electrode concealment, visible jaw/throat motion, and open-vocabulary DIY reliability challenges.

### Subsystems
- **Input**
  - **Surface EMG (`firmware/emg-node`):** Forearm or fabric-embedded sensors ($15–$40/module), low draw; supports binary triggers, chording, and EMG+IMU fusion.
  - **Inertial Ring (`firmware/ring-imu`):** IMU-based finger-tap, discrete macro triggers, and micro-handwriting detection (jewelry form factor).
  - **Sub-Vocal (`firmware/subvocal-future`):** *Deprioritized* — throat/collar silent-speech sensing.
- **Output (`firmware/output-node`)**
  - **Vibrotactile Array:** Tactile matrix ($1–$2/actuator; $20–$50/array) — high resolution on fingertips/inner wrist, lower spatial resolution on spine/thigh. ~20–40 WPM cognitive ceiling.
  - **Bone Conduction:** Transducer hidden under hair ($5–$20) with skin-safe adhesive or hair-anchored clip; high draw requiring strict sleep/duty-cycling.
- **Host / Compression (`src/discreet_comms`)**
  - **BLE Hub (`ble/`):** Async GATT client via `bleak`.
  - **DSP (`dsp/`):** Surface EMG filtering, envelope & burst onset detection (`scipy`, `neurokit2`), IMU gesture segmentation.
  - **Encoding & Semantic Compression (`encoding/`):**
    - Discrete macro/menu triggers & binary/Morse baseline (~15–30 WPM)
    - Micro-handwriting (~15–30 WPM)
    - Chording / stenography (~60–100+ WPM)
    - Telegraphic output, domain-specific codebooks, structured/indexed responses, and asymmetric AI expansion.

## Development Environment (`otter-vnic` + Local Flashing)

- **Python:** Managed with `uv` (`Python 3.12`). Run tests offline with `uv run --offline pytest`.
- **Firmware:** Built with PlatformIO (`pio run`) / Arduino CLI (`arduino-cli compile`) / `arm-none-eabi-gcc`.
- **Note on Hardware Flashing:** Remote builds run on `otter-vnic` (`aarch64`); flash over USB (`esptool`, `mpremote`, `pio run -t upload`) and run live BLE tests from your local workstation or wearable host (e.g. Raspberry Pi).
