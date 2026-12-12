# Technical Literature & Reference Repositories

This document indexes the cloned open-source reference repositories in `references/` (excluded from git via `.gitignore`) alongside the primary HCI, haptics, biosensing, and LLM-compression literature guiding `discreet-comms`.

> **Roadmap Note:** The current build prioritizes the **surface EMG band and vibrotactile array**. Bone conduction and subvocal sensing are deferred. Oral/tooth-click and lower-priority wearable concepts are tracked here for architectural comparison.

## 1. Installed Open-Source Reference Repositories (`references/`)

Run `./scripts/fetch_references.sh` after cloning `discreet-comms` to populate `references/`.

| Local Path (`.gitignore`) | Upstream Repository | Focus & Relevance to `discreet-comms` |
| :--- | :--- | :--- |
| `references/generic-neuromotor-interface` | [`facebookresearch/generic-neuromotor-interface`](https://github.com/facebookresearch/generic-neuromotor-interface) | Companion code for Meta CTRL-Labs *Nature* 2025 (`sEMG-RD`): 16-ch bipolar wrist sEMG models (2 kHz), gesture & handwriting decoding, HDF5 data tooling. |
| `references/emg2qwerty` | [`facebookresearch/emg2qwerty`](https://github.com/facebookresearch/emg2qwerty) | Meta Reality Labs sEMG touch-typing dataset & baseline neural decoders. |
| `references/emg2pose` | [`facebookresearch/emg2pose`](https://github.com/facebookresearch/emg2pose) | Meta Reality Labs wrist sEMG hand/finger pose estimation benchmarks & data loaders. |
| `references/OpenBCI_Ganglion_Library` | [`OpenBCI/OpenBCI_Ganglion_Library`](https://github.com/OpenBCI/OpenBCI_Ganglion_Library) | Open-source 4-ch BLE biosensing firmware reference (contrast 200 Hz Ganglion BLE rate vs ≥1 kHz needed for fine sEMG decoding). |
| `references/Ganglion_Hardware_Design_Files` | [`OpenBCI/Ganglion_Hardware_Design_Files`](https://github.com/OpenBCI/Ganglion_Hardware_Design_Files) | KiCad schematics (`Ganglion_SCH.pdf`) & BOM for compact BLE analog front-end (AFE) hardware design. |
| `references/BioAmp-EXG-Pill` | [`upsidedownlabs/BioAmp-EXG-Pill`](https://github.com/upsidedownlabs/BioAmp-EXG-Pill) | Low-cost open-source KiCad schematic, BOM (`ibom.html`), and discrete quad op-amp biopotential analog front-end (AFE) + EMG filter reference. |
| `references/audio-to-tactile` | [`google/audio-to-tactile`](https://github.com/google/audio-to-tactile) | Google Research **Vibrotactile Haptics Platform (VHP, UIST 2021)**: 12-ch 2 kHz nRF52840 haptic driver firmware, Altium bracelet layouts, actuator load/contact sensing, and phoneme/audio-to-tactile DSP (directly informs custom driver builds vs COTS ERMs/LRAs and `TAPS`-style encoding). |
| `references/RingIO` | [`Human-Computer-Integration-Lab/RingIO`](https://github.com/Human-Computer-Integration-Lab/RingIO) | UChicago HCI Lab (**ACM UIST 2026**): eyes-free smart ring schematics & fPCBs combining outer capacitive touch input with inner electrotactile feedback. |
| `references/TactDeform` | [`aid-lab-org/TactDeform`](https://github.com/aid-lab-org/TactDeform) | **ACM CHI 2026**: 32-electrode electrotactile fingerpad spatial feedback framework. |
| `references/SpeakFaster` | [`TeamGleason/SpeakFaster`](https://github.com/TeamGleason/SpeakFaster) | Google Research + Team Gleason (*Nature Communications* 2024): LLM-powered abbreviation/keyword expansion pipeline & observer/evaluation tooling. |

---

## 2. Engineering & Literature Synthesis

### Concealed Input Modalities (Non-Subvocal)
- **Wrist/Forearm sEMG — Meta / CTRL-Labs `sEMG-RD` (*Nature*, 2025; Kaifosh, Reardon et al.):** 48 gold-plated dry-electrode pins configured into 16 bipolar channels (2 kHz sampling, 2.46 µVrms noise floor); generic model trained across 6,527 participants achieved 20.9 WPM closed-loop air-handwriting (83% of 25.1 WPM unencumbered baseline), 0.88 discrete gesture detections/s, and 0.66 target acquisitions/s without user calibration. Personalization improved handwriting decoding by 16%, and online CER dropped from ~35% to ~25% with practice.
- **Intra-Oral Magnetic Tracking — Tongue Drive System (Ghovanloo et al., *J. Neural Eng.* / IEEE / PubMed 2010; RESNA 2011):** Permanent magnet on the tongue tracked by external headset or intra-oral brace. Reached ~95–120 bits/min across 6 discrete commands (>90% accuracy at ~1.0 s response time; up to ~150 bits/min at 100% accuracy in lab trials) and 2.1–2.7 bits/s Fitts's law throughput on 1D tapping.
- **Intra-Oral Palate Touchpads — `TongueBoard` (Li et al., ACM CHI 2019) & `MouthPad` (Draghici et al., IEEE MeMeA 2013 / Augmental):** Capacitive sensor matrix on the palate for absolute 2D tongue tracking and non-vocalized gesture/input with zero external visibility.
- **Bio-Acoustic Tooth Clicks — `Bitey` (Ashbrook et al., ACM MobileHCI 2016) & `TeethTap` (Xu et al., ACM IUI 2021):** `Bitey` captures ~10 ms tooth clicks via a ~$9 piezoelectric bone-conduction mic above the ear (up to 5 tooth pairs, up to 94% lab accuracy; degrades in ambient noise). `TeethTap` fuses IMU + acoustic sensing on an earpiece/mastoid/mandibular condyle (4 tooth groups at 89% accuracy under walking/speaking/eating noise).
- **Subtle Head/Ear IMU — `HeadText` (2022):** Under-ear IMU with KNN-DTW gesture classification (94% accuracy) reached 9.84 WPM average text entry (10.65 WPM peak).
- **Foot/Toe Input (`TicTacToes`, `Toe Tap` CHI 2025, HMD foot-text studies):** Completely hidden inside footwear; discrete foot text entry reaches ~11.30 WPM in novices, while toe micro-gestures remain suited mainly for low-bandwidth mode switching.

### Concealed Output Modalities & Psychophysical Ceilings

#### Tactile Channel Capacity (Information Theory Bounds)
- **Natural Upper Bound (Tadoma):** ~12 bits/s (60–80 WPM in expert deaf-blind users).
- **Multi-Finger Broadband Mechanical (`TACTUATOR`, Tan et al., 1999):** Peak 12 bits/s at 2–3 items/s (~350 ms stimulus onset asynchrony).
- **Historical Benchmarks:** Geldard's *Vibratese* (1957) hit 38 WPM (~5.1 bits/s); *Optacon* (Cholewiak et al., 1993) hit 40 WPM (~5.4 bits/s, scaling to 50–100 WPM after dozens of hours of practice).
- **Site Comparison (Azadi & Jones):** Maximum tacton information transfer rate reached 7 bits/s at the wrist vs. 5 bits/s at the fingertip; channel capacity and amplitude discrimination dominate over static two-point acuity.

#### Spatial Masking Limits (Concealed Body Sites)
- **Forearm:** Static two-point limen is ~40 mm; vibrotactile localization at 25 mm volar spacing collapses to ~40% in the array center (Cholewiak & Collins, 2003), requiring 60–80 mm spacing for reliable spatial localization.
- **Lower Back / Torso (Novich & Eagleman, *Exp. Brain Res.* 2015):** Requires ≥6 cm horizontal actuator spacing to exceed 80% discrimination. Single-motor intensity modulation yields <1 bit; 45 ms spatiotemporal sweeps yielded 1.10–1.65 bits in the best trained participant.

#### Speech-to-Touch & Alternative Concealed Outputs
- **TActile Phonemic Sleeve (`TAPS` — Reed et al., 2019; Tan et al., 2020; Martinez et al., *IEEE Trans. Haptics* 2021; Jung et al., *Virtual Worlds* 2024):** 4×6 (24 tactors) forearm sleeve encoding 39 English phonemes (later revised to 49 frequency-weighted codes) at ~40 WPM presentation rate. Learners acquired 500 words in ≤8 hours, reached 83.3% accuracy on 49 codes (75.7% retention), and ~65% word recognition in 2–6 word phrases. *(Lab hardware; Google `audio-to-tactile` VHP is the closest open-source hardware/software platform.)*
- **Electrotactile Arrays (Zero Acoustic Leakage, Sub-mm Flexible PCBs):**
  - 30-pad / multi-channel electrotactile grids (see `references/TactDeform` for 32-electrode CHI 2026 fingerpad hardware/VR patterns).
  - `RingIO` (Chien & Lopes, ACM UIST 2026 — cloned in `references/RingIO`): 79.8% ± 0.6% overall animation recognition (up to 88.8% ± 1.0% on sweep) and <30° localization error on a single finger.
  - Unobtrusive fingertip edge FPC stimulation (Jiang, Fan et al., ACM CHI 2024): peaked at 0.5 s pulses with 0.12 s intervals.
- **Skin-Drive Bone Conduction Physics (Toll et al., *Int. J. Audiol.* 2011; Lau, 1986; Reinfeldt et al., *Med. Devices* 2015):** Clinical calibration standard is 5.4 N static clamping force; thresholds shift by ~1–2 dB across 2.4–5.4 N while >6.4 N causes discomfort/pain (lower forces ~2–3 N improve wear comfort). Hair/uncoupled skin placement degrades skull transmission.
- **Intra-Oral Tooth Bone Conduction (Sonitus `SoundBite`):** Piezoelectric transducer clipped onto upper molars transmits vibrations directly through the tooth to the skull/cochlea without external bands or skin attenuation.

### Breaking the Low-Bitrate Bottleneck via LLM Compression
- **Abbreviation Expansion (`SpeakFaster` — Cai, Venugopalan et al., *Nature Communications* 2024 — cloned in `references/SpeakFaster`):** Fine-tuned 64B LaMDA models (`KeywordAE`, `FillMask`) expand word-initial strings conditioned on dialogue history; 57% fewer motor actions than Gboard baseline and 29–60% faster text entry for ALS eye-gaze users (20–30 WPM).
- **Adjacent LLM Text-Entry Works (paper-only):** `SkipWriter` (ACM UIST) expands prefix-based abbreviated handwriting (~60% pen travel reduction, ~25.8 WPM); `KeySense` (ACM CHI) uses cognitive-motor timing + fine-tuned LLM decoding for hands-down ten-finger touchscreen typing.

### Hardware Realities & DIY Failure Modes

| Parameter | Clinical / Frontier Benchmark | Typical Open-Source / DIY Reality | Engineering Impact |
| :--- | :--- | :--- | :--- |
| **sEMG Analog Front End** | Meta `sEMG-RD`: 16 bipolar ch, 2 kHz, 2.46 µVrms, >4 hr BLE | OpenBCI Ganglion: 4 ch, 24-bit, 200 Hz, 106 dB CMRR, 0.1 GΩ input Z, 8 hr BLE; Cyton (ADS1299): 250 Hz default, ~8.85 µVrms pre-movement noise | 200–250 Hz undersamples sEMG spectrum (20–450 Hz); ≥1 kHz required for fine finger decoding |
| **Electrode Interface** | Wet Ag/AgCl hydrogel (low Z, high SNR) | Dry stainless steel / brass / CB-PDMS / Ti-TPU: higher skin impedance, lower raw SNR, ~15 min settling time | Severe motion artifacts and baseline drift in textile sleeves without GΩ-class active buffering |
| **Tactile Driver** | 24-channel broadband voice-coil tactors (`TAPS`) / 12-ch VHP (`audio-to-tactile`) | Cheap resonant ERMs/LRAs | ERMs have slow spin-up (>50 ms), degrading temporal coding; LRAs emit audible buzz in quiet rooms |

### Earlier design alternatives for maximum concealment and throughput
1. **Input:** Clothing-covered dry-electrode sEMG (4–8+ channels at ≥1 kHz) paired with `SpeakFaster`-style LLM abbreviation expansion (or intra-oral/tooth-click input for zero external visibility).
2. **Output:** Concealed electrotactile FPC array (`RingIO` / fingertip/wrist) for silent, sub-mm, 5–7+ bits/s feedback avoiding spinal spatial masking, OR clipped/adhered bone conduction when audio isolation allows.
