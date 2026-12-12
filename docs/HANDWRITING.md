# Microhandwriting trials

The first question is whether a personal classifier can recover ten tiny handwritten digits from the band after taking it off and putting it back on. The second is whether a vibration after writing contaminates the signal. Start with fixed writing windows, then test [automatic boundaries](#try-unpaced-strings) using short strings with brief pauses. Joined handwriting and letters remain open problems.

## Try without parts

```sh
uv run --offline discreet-comms demo
```

This writes and reads two temporary sessions, fits a classifier and prints a confusion matrix. The input consists of **invented pairs of noisy bursts** with known channel and time patterns. It also concatenates three held-out examples and attempts to find the digit boundaries. This checks the software path only. The demo deliberately uses no physical output.

## Check signal and collect sessions

Set `BAND` and `ARRAY` from the [hardware guide](BUILD.md). For band-only capture you only need `BAND`. Close other clients. Keep the other arm still when trying a digit. Record which arm, band orientation, writing surface, approximate character height and posture you used. For example, try writing in a 5 mm box with a fingertip on paper. Keep these choices consistent between sessions.

```sh
uv run --offline discreet-comms signal --band "$BAND"
uv run --offline discreet-comms capture recordings/train --band "$BAND" --rounds 6
```

The signal check gives four seconds each for quiet and tiny writing. Look at delivery rate and the changes in per-channel RMS. A constant channel or over 1% samples at the ADC limits fails the check. Check fit and repeat if writing looks indistinguishable from rest. A larger movement is useful for diagnosis. Keep diagnostic movements out of the tiny-writing training set.

Each round presents every digit and two controls in shuffled order. At **Prepare** read the prompt, then at **GO** write one small digit within 1.6 seconds. For **rest** stay still. For **motion** perform an ordinary non-writing movement, such as shifting your grip. At **Relax** release and rest. A six-round session is 72 trials, roughly four minutes. Completed trials are saved individually. An interrupted or failed session keeps the files already saved. Start again in a new folder so that two fittings cannot be mixed.

Remove and refit the band. Check the signal again. Keep this second session separate while selecting features or adjusting thresholds.

```sh
uv run --offline discreet-comms signal --band "$BAND"
uv run --offline discreet-comms capture recordings/refit --band "$BAND" --rounds 4
uv run --offline discreet-comms score recordings/train recordings/refit
```

Read across each row for the model's predictions. The diagonal counts correct answers. `?` means the leading score beat the next by less than 0.15. Count all rejected digits as misses. Report the number of false digits separately for rest and ordinary movement. These are rates per prompted window. They do not estimate accidental activations per hour of daily wear.

The classifier uses a 30–400 Hz bandpass and log power in 1, 4 and 8 time bins across the writing window. Feature scaling and the ridge classifier fit on the training session only. The score margin is a starting heuristic. As a preliminary engineering target, try for at least 36/40 correct with no false digits in eight control windows. Repeat on new fittings and collect longer negative trials before making claims about reliability. A score on one small session is weak evidence.

## Add feedback

First complete the [array checks and blind study](BUILD.md#verify-before-wear) and the [quiet motor pickup test](MEASUREMENTS.md#2-measure-motor-pickup-while-resting). With both devices connected, the array requires a local button press at the start. Arm it with the other hand before the first prompt.

```sh
uv run --offline discreet-comms capture recordings/paired --band "$BAND" --array "$ARRAY" --rounds 4
uv run --offline discreet-comms score recordings/train recordings/paired
uv run --offline discreet-comms write recordings/train --band "$BAND" --array "$ARRAY" --length 3
```

In **capture**, two of four trials per class are silent, one gets a forward sweep and one a reverse sweep. The direction carries no information about the label. The extra 800 ms after the writing interval includes feedback and recovery. Compare the reported post-writing RMS with silent trials. Inspect individual traces if it rises. Muscle release and movement can also change RMS. The classifier never reads this interval.

In **write**, choose any digit at each GO. After the whole string, a wrist-to-elbow sweep means the reader produced a digit at every position. Elbow-to-wrist means at least one slot was rejected. Acceptance cannot guarantee a correct transcription. Length is limited to 20 paced digits per arm cycle. No action, typing, recording or network message is triggered by the decoded text. Review printed output against the intended string.

## Try unpaced strings

Once the isolated digits work, try three digits per prompt with no individual GO signals between them. Leave roughly 400 ms of quiet between characters at first. Each trial gives 4.8 seconds to write, then 800 ms for the acknowledgement and recovery. Use a new fitting for evaluation.

```sh
uv run --offline discreet-comms strings recordings/train recordings/strings-01 --band "$BAND" --array "$ARRAY" --trials 10
uv run --offline discreet-comms strings recordings/train recordings/free-01 --band "$BAND" --array "$ARRAY"
```

The first command displays random three-digit prompts. It reports total insertions, deletions and substitutions divided by the number of intended digits. A missed character counts even when no burst is detected. The second command lets you choose your own short string for one trial. **Both commands save the raw recording and decoded text.** Do not enter real PINs or other sensitive information.

The decoder receives no expected length or target. It looks for elevated activity in the two strongest rest-normalized channels using 40 ms frames. Training examples set the quiet gap to bridge within a digit, limited to 120–360 ms. At least two active frames are required. Each group is centred in a 1.6 s window padded with resting data from training. Clipped time boundaries and groups over 1.6 s yield a question mark. A merged pair or a missing digit can still produce an accepted string. A forward sweep indicates a nonempty prediction with no question marks. A reverse sweep requests another attempt. The cue does not depend on whether the transcription matches the prompt.

The string directory stores one NPZ per trial. Each file includes 5600 × 8 raw samples, 350 packet timestamps, the training ID, target (empty for free input), prediction and inferred half-open start/end sample pairs in `intervals`. The last 800 samples are excluded from decoding. The remaining timing fields follow the table below.

To compare transcription after silence and vibration, use the [paired string experiment](MEASUREMENTS.md#3-check-the-next-handwritten-string).

## Raw format and timing

Each folder contains `session.json` with a unique ID, source, rate, channel count, round count, shuffle seed and feedback setting. Each `NNNN.npz` contains the following arrays or scalars. Open with `numpy.load(path, allow_pickle=False)`.

| Field | Meaning |
| --- | --- |
| `raw` | 2400 × 8 unsigned 8-bit ADC values in channel order. Rows 0–1599 are the writing window. |
| `label`, `cue` | Prompt and assigned response |
| `prompt_ns` | Host monotonic time just after printing GO |
| `arrival_ns` | Host monotonic time for each of 150 reassembled 16-row packets |
| `sent_ns`, `received_ns` | Host command and completion times, equal for silent trials |
| `edges_ms` | Controller transition times relative to command execution, empty for silent trials |

The [manufacturer's SDK manual](https://developer.oymotion.com/SDK/gForceSDK/) and [Python protocol implementation](https://github.com/oymotion/gForceSDKPython/blob/master/gforce.py) define the wire format. The client requests and reads back 1000 Hz, channel mask 0xFF, 128 payload bytes and 8-bit resolution. It reassembles 0xFF countdown fragments and expects a 0x08 raw packet. A first partial time window is avoided by skipping one packet after GO. Fragment gaps, delivery stalls above 120 ms, or a measured rate outside ±6% abort capture. These limits are provisional. The raw payload has no sample counter. A missing whole notification can go undetected. BLE buffering and display latency affect alignment. The two devices do not share a sample clock.

Keep EMG files local. The repository ignores `recordings/` at its root. Other paths are not covered. Use new directories and avoid identifying names. A saved dataset contains personal biosignals.
