# Agent Instructions for discreet-comms

- **Python environment:** Use `.venv` via `uv run --offline pytest` / `uv run --offline python` (required inside sandboxed Codex sessions with no network access).
- **Firmware builds:** Prefer PlatformIO (`pio run`) or `arduino-cli compile` using pre-cached platforms/cores.
- **Offline Reference Codebases:** `references/` (gitignored; see `docs/LITERATURE.md`) contains local read-only clones of upstream hardware, firmware, haptics, sEMG, and LLM-compression projects (`generic-neuromotor-interface`, `emg2qwerty`, `emg2pose`, `audio-to-tactile`, `RingIO`, `TactDeform`, `OpenBCI_Ganglion_Library`, `Ganglion_Hardware_Design_Files`, `SpeakFaster`). Inspect them directly inside the sandbox instead of fetching over the network.
- **Input priority:** Focus first on microhandwriting with the surface EMG band. Keep binary and sequential input as baselines, with chording and stenography as follow-up options. Ring IMU, BLE power/sleep and low-bitrate compression remain on the roadmap.
- **Output priority:** Focus exclusively on the vibrotactile array for now. Revisit bone conduction after validating vibrotactile feedback. Keep electrotactile FPC and subvocal sensing deferred.
