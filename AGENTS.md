# Agent Instructions for discreet-comms

- **Python environment:** Use `.venv` via `uv run --offline pytest` / `uv run --offline python` (required inside sandboxed Codex sessions with no network access).
- **Firmware builds:** Prefer PlatformIO (`pio run`) or `arduino-cli compile` using pre-cached platforms/cores.
- **Project priority:** Prioritize Surface EMG, Inertial Ring, Vibrotactile Array, Bone Conduction, BLE power/sleep architecture, and low-bitrate semantic compression / chording / macro triggers. **Sub-vocal sensing is deprioritized (last on the roadmap)** — do not invest effort there unless explicitly requested.
