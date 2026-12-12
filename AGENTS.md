# Agent Instructions for discreet-comms

- **Python environment:** Use `.venv` via `uv run --offline pytest` / `uv run --offline python` (required inside sandboxed Codex sessions with no network access).
- **Firmware builds:** Prefer PlatformIO (`pio run`) or `arduino-cli compile` using pre-cached platforms/cores.
- **Offline Reference Codebases:** `references/` (gitignored; see `docs/LITERATURE.md`) contains local read-only clones of upstream hardware, firmware, haptics, sEMG, and LLM-compression projects (`generic-neuromotor-interface`, `emg2qwerty`, `emg2pose`, `audio-to-tactile`, `RingIO`, `TactDeform`, `OpenBCI_Ganglion_Library`, `Ganglion_Hardware_Design_Files`, `SpeakFaster`). Inspect them directly inside the sandbox instead of fetching over the network.
- **Project priority:** Prioritize Surface EMG, Inertial Ring, Vibrotactile Array / Electrotactile FPC, Bone Conduction, BLE power/sleep architecture, and low-bitrate semantic compression / chording / macro triggers. **Sub-vocal sensing is deprioritized (last on the roadmap)** — do not invest effort there unless explicitly requested.
