# Discrete I/O System Design Overview

## First microhandwriting experiment

The [prototype build](BUILD.md) and [trial protocol](HANDWRITING.md) implement paced digits, automatic boundaries for short strings with pauses and a three-site acknowledgement. The commercial band targets eight channels at 1000 Hz. Continuous handwriting remains an experiment.

Can the EMG band distinguish tiny handwritten characters after the wearer takes it off and puts it back on? The [two-gesture bench](BENCH.md) provides a binary baseline. It classifies duration alone, so the handwriting experiment needs to preserve the signal across channels and time.

1. Record small handwritten digits 0–9 in shuffled order, plus rest and ordinary hand movements. Save synchronized raw EMG, the prompt, trial boundaries and a session ID. Start with isolated digits to separate recognition errors from errors finding character boundaries.
2. Fit a personal classifier on one session. Test on a separate session after refitting the band. Report which digits get confused and how often ordinary movement produces a digit. Then try short strings without supplied character boundaries and measure character error rate.
3. Compare silent trials with vibrotactile acknowledgement **after each string**. The bench ignores input for at least 330 ms per sweep, so per-character feedback could erase part of the next stroke. Measure missed strokes and whether the wearer can distinguish the cues before moving on to bone conduction.

The local [handwriting model configuration](../references/generic-neuromotor-interface/config/lightning_module/handwriting_module.yaml) uses 16 channels. The [reference data guide](../references/generic-neuromotor-interface/README.md#handwriting) describes prompt timing. Whether eight channels suffice and how small the writing can be remain open questions.

Binary and sequential input remain useful comparisons. Chording and stenography are follow-up options. Subvocal sensing stays deferred.

The comparisons below describe candidate designs. Costs, throughput and runtime are planning estimates. See [literature notes](LITERATURE.md) for context.

## Discrete I/O System Summary

### Input
- **Surface EMG:** Forearm or fabric-embedded sensors tracking muscle twitches ($15–$40/module).
- **Inertial Ring:** IMU-based finger-tap/gesture detection (few dollars/chip; visible as jewelry).
- **Sub-vocal Sensors *(Deprioritized)*:** Throat/collar sensors reading silent speech micro-movements (mouth movement remains partially visible).

### Output
- **Vibrotactile Array:** Tactile matrix ($1–$2/actuator; $20–$50/array). High resolution on fingertips/inner wrist; concealed with lower spatial resolution on spine/thigh.
- **Bone Conduction (later):** Transducer hidden under hair ($5–$20). Requires clamping pressure via medical-grade skin adhesive or hair-anchored clips.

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
- **Micro-Handwriting (IMU / EMG):** Start with forearm EMG. Evaluate the ring IMU later if direction or stroke boundaries are hard to recover.
- **Chording & Stenography:** Multi-channel EMG or multi-sensor rings/glove, ~60–100+ WPM trained, steep learning curve + EMG cross-talk.
- **Discrete Macro / Menu Triggers:** 1–2 minimal sensors, command-level throughput, virtually undetectable and highly reliable.
- **Sub-Vocalization *(Deprioritized / Last)*:** Neck/jawline EMG, high potential for closed vocabulary, hard to conceal and prone to visible jaw/throat movement.
