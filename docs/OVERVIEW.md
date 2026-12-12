# Discrete I/O System Design Overview

## Priority Order
1. **Inertial Ring + Discrete Macro / Binary Triggers** (fastest path to working concealable input)
2. **Surface EMG + Chording / Micro-Handwriting** (higher throughput up to ~60–100 WPM)
3. **Vibrotactile Array + Bone Conduction + Low-Power Sleep** (20–40 WPM output + 4–12 hr target)
4. **Low-Bitrate Semantic Compression & Asymmetric AI Expansion** (telegraphic, codebooks, indexed/structured replies)
5. **Sub-Vocal Sensors *(Deprioritized / Last)*** — deferred due to throat/jaw electrode visibility, involuntary mouth/jaw motion, and open-vocabulary DIY complexity.

## Discrete I/O System Summary

### Input
- **Surface EMG:** Forearm or fabric-embedded sensors tracking muscle twitches ($15–$40/module).
- **Inertial Ring:** IMU-based finger-tap/gesture detection (few dollars/chip; visible as jewelry).
- **Sub-vocal Sensors *(Deprioritized)*:** Throat/collar sensors reading silent speech micro-movements (mouth movement remains partially visible).

### Output
- **Vibrotactile Array:** Tactile matrix ($1–$2/actuator; $20–$50/array). High resolution on fingertips/inner wrist; concealed with lower spatial resolution on spine/thigh.
- **Bone Conduction:** Transducer hidden under hair ($5–$20). Requires clamping pressure via medical-grade skin adhesive or hair-anchored clips.

### Performance & Power
- **Throughput:** ~60–100 WPM input (fatigue-limited); ~20–40 WPM output (cognitive blur-limited).
- **Architecture:** Wireless (Bluetooth) to eliminate visible wires; small compute host (e.g., Raspberry Pi/MCU).
- **Battery:** Coin cells or micro-LiPo; ~4–12 hrs active use (EMG low draw, bone conduction high draw; requires aggressive sleep modes).

## Low-Bitrate Throughput & Semantic Compression
- **Character-Level (e.g., Morse):** High overhead, low bit rate (~15–30 WPM).
- **Token/Word-Level (Chording):** Map simultaneous muscle/tactile patterns to whole words, phonemes, or sub-word tokens (~60–100+ WPM trained).
- **Telegraphic Output:** Strip filler, syntax, and articles; transmit high-entropy keywords.
- **Domain-Specific Codebooks:** Short gestures/pulses mapped to frequent concepts, formulas, or commands.
- **Asymmetric AI Expansion:** Minimal shorthand cues expanded using the LLM's context window.
- **Structured/Indexed Responses:** Binary flags, multiple-choice indices, or scalar ratings instead of free text.

## Discrete Input Methods Comparison
- **Binary / Sequential (Morse):** 1 sensor, ~15–30 WPM, highest concealability, high cognitive/time overhead.
- **Micro-Handwriting (IMU / EMG):** Ring IMU or forearm EMG, ~15–30 WPM, zero learning curve, continuous motion visibility + segmentation errors.
- **Chording & Stenography:** Multi-channel EMG or multi-sensor rings/glove, ~60–100+ WPM trained, steep learning curve + EMG cross-talk.
- **Discrete Macro / Menu Triggers:** 1–2 minimal sensors, command-level throughput, virtually undetectable and highly reliable.
- **Sub-Vocalization *(Deprioritized / Last)*:** Neck/jawline EMG, high potential for closed vocabulary, hard to conceal and prone to visible jaw/throat movement.
