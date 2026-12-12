# Verify the motors and the EMG link

Start with the [build and unloaded checks](BUILD.md#verify-before-wear). The checks below answer three different questions. Does the hardware follow the command? Does the resting band pick up the cue? Does the cue affect the next string? A good result on one cannot establish the others.

## 1. Check physical drive and vibration

Work on the bench with the sleeve off the body. Keep instruments away from the EMG band. Use the Feather ground as the reference for logic and supply measurements on the sleeve. The following measurements need a scope or a synchronized data recorder. Take the motor controller's BLE response as a separate piece of evidence.

1. For each site, mount a contact microphone with a suitable preamp or an accelerometer with an analog output on the pocket. Keep the sensor orientation, gain and pressure consistent. Measure the response to one pulse at a time. Capture all three driver inputs and the vibration channel on the same timebase.
2. Trigger on the first rising edge. Include at least 150 ms before and 400 ms after that edge. Record uniform samples at 2 kHz or faster, preferably faster for GPIO glitches. Export sampled values, including idle periods. An edge-only event list cannot be used.
3. To check the supply, record VM with S1 closed. With four inputs, replace the vibration sensor with the VM probe and repeat the trial. Measure startup current separately. Inspect the scope at higher bandwidth for short spikes or dips that may be absent from the export.
4. Repeat with both sweeps. For these, omit the vibration column because a single contact sensor cannot distinguish ringing from the neighboring motor starting.

For example, command site 2, save the trace, then analyze that file. Repeat with each cue using a fresh trace. Set `ARRAY` using the [scan instructions](BUILD.md#install-the-controller-and-host).

```sh
uv run --offline discreet-comms array 2 --array "$ARRAY"
uv run --offline discreet-comms trace 2 recordings/site2.csv
uv run --offline discreet-comms array forward --array "$ARRAY"
uv run --offline discreet-comms trace forward recordings/forward.csv
```

Choose one CSV header below. The three GPIO columns are always in site order. Use `d9,d10,d11` for binary samples or `d9_v,d10_v,d11_v` for volts. The latter use a 1.65 V crossing threshold. The timestamps are seconds. Remove instrument metadata above the header. Either or both final columns can be omitted. The vibration channel takes the raw sensor signal in consistent linear units, including its background noise.

```csv
time_s,d9,d10,d11,vm_v,vibration
```

```csv
time_s,d9_v,d10_v,d11_v,vm_v,vibration
```

The checker flags missing, extra or overlapping pulses and incorrect pin order. It compares timings and widths to the programmed pattern within 10 ms plus one sample. The permitted sampled VM interval is 3.0–3.8 V, the overlap between the [driver supply specification](https://learn.adafruit.com/adafruit-mosfet-driver/pinouts) and [rated motor voltage](https://www.adafruit.com/product/1201). A file without VM can only check other channels.

For a single motor the software subtracts the pre-trigger mean, measures RMS in 10 ms bins and takes the median pre-trigger RMS as the noise floor. The first two consecutive bins at least four times that floor mark approximate onset. The last bin at least twice the floor estimates the end. The test rejects a noisy or missing baseline, undetected response or failure to settle by 370 ms. These are experimental thresholds. Check for saturated sensors and unrelated movement in the raw recording. A response lasting beyond 100 ms can mask the next site. Compare the timing with the [blinded direction study](BUILD.md#verify-before-wear) before changing the sweep.

## 2. Measure motor pickup while resting

After the separate hardware and signal checks, disconnect all probes and USB, use battery power and wear the band and sleeve on opposite arms. Support both hands. The first command below connects both devices. The second reanalyzes the same folder offline without driving any motors.

```sh
uv run --offline discreet-comms coupling recordings/quiet-01 --band "$BAND" --array "$ARRAY" --rounds 5
uv run --offline discreet-comms coupling recordings/quiet-01 --plot recordings/quiet-01.png
```

Each randomized round contains silence, one pulse at each site and one sweep in each direction. Leave both arms still throughout. Five rounds take about 75 seconds. The log stores the order in `coupling.json` and saves one [raw trial](HANDWRITING.md#raw-format-and-timing) per cue. Treat these files as private biosignals.

The host finds both devices before connecting. It opens the array connection, starts the band and checks delivery with both links up before requesting physical arming. This avoids [Bleak's implicit second scan](https://bleak.readthedocs.io/en/stable/api/client.html). A failed setup will not send a vibration command. When the session exits the host attempts to stop the array first.

For each channel, compare 30–400 Hz power during the 800 ms following the pre-cue window with power in the preceding 800 ms. Divide that ratio by the silent ratio for the same round, convert to dB and take the median across rounds. Zero dB means a change similar to silence. The early window spans 0–400 ms. The late window spans 480–760 ms. The two summary columns show the largest channel median in each window. The plot shows each channel in 40 ms bins. Colors saturate at ±12 dB. The controller receipt must arrive by the end of the early window for comparison.

The timing reference is the end of the pre-cue EMG window. Bluetooth buffering and motor spin-up affect the actual onset. A larger response might reflect movement, a reflex, electrical pickup or a combination. Repeat suspect conditions off-body with the sleeve resting on a separate surface and the band still worn. A quiet band alone cannot establish that a motor moved.

## 3. Check the next handwritten string

Collect [personal training data](HANDWRITING.md#check-signal-and-collect-sessions) first. Use a fresh band fitting. This comparison is sensitive to the interval between strings, so keep the same timing across runs.

```sh
uv run --offline discreet-comms strings recordings/train recordings/pairs-01 --band "$BAND" --array "$ARRAY" --pairs 10
```

A lead-in prompt establishes the first condition. Each subsequent pair repeats the same three-digit target twice. One attempt follows a sweep and one follows silence. The order is balanced across an even number of pairs and shuffled. After a trial assigned a sweep, its prediction controls the direction as in [unpaced writing](HANDWRITING.md#try-unpaced-strings). The decoder receives no target or score. The screen hides running results to limit visual feedback. The final trial ends in silence.

The report compares character error rates and counts pairs where feedback preceded more, fewer or equal edits. The unscored lead-in has pair index −1. Each trial stores the preceding cue in `previous_cue` and its own outgoing cue in `cue`. The first attempt in a pair can benefit less from practice than the second. Repeating the test on another fitting helps check consistency. This measures carryover across the current 800 ms recovery and one-second preparation interval. It cannot establish performance with continuous, overlapping writing and vibration.
