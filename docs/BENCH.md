# EMG band and vibrotactile array bench

The first question is whether a single muscle signal can reliably request two distinguishable responses. The host replays samples on a simulated clock. It has no connection to a sensor, BLE link or physical motor driver.

## Run a trial

```sh
uv run --offline discreet-comms bench --plot bench.png
uv run --offline discreet-comms bench trial.csv --rate 2000 --plot trial.png
```

The first command generates four seconds of seeded noise with two injected bursts. The second uses your own recording. Omit `--plot` for text only. Each output row gives the decision time from the start of the recording, the gesture, the estimated active duration and the site order.

Supply one raw channel in consistent units, before rectification or smoothing. Use the actual rate in Hz, a multiple of 100 at or above 1000. Include one second of quiet rest up front and leave time for release at the end. The two columns must start like this example.

```csv
sample,emg
0,0.37
1,-0.26
2,0.18
```

Use zero-based consecutive acquisition indices. Preserve gaps so replay can reject missing data. Renumbering rows after a dropout hides lost time. Only complete 10 ms frames are processed. An unfinished contraction produces no command.

## Read the timeline

The top trace shows root mean square (RMS) amplitude in 10 ms frames after a causal 30–400 Hz bandpass. The detector skips 100 ms of filter startup and takes the median resting RMS over the rest of the first second. A frame at or above four times that baseline starts a candidate. Five consecutive frames below twice baseline confirm release. The duration excludes those five frames.

| Estimated activity | Scheduled response |
| --- | --- |
| 80–300 ms | Short flex, sites 1 → 2 → 3 |
| 450–1200 ms | Hold, sites 3 → 2 → 1 |
| Other | Ignore, including the gap between gestures |

The shaded bursts are accepted gestures. The first pulse starts at the decision time, after release confirmation. The bottom rows show three 80 ms pulses spaced 100 ms from onset to onset. The demo should decide at 1.63 s and 3.11 s. These timings exclude transmission and motor startup.

The demo spike is too short to count. The simulated 170 Hz pickup during each sweep crosses the trigger threshold. To prevent a feedback loop, the detector keeps filtering but ignores gestures throughout the 280 ms sweep and waits for 50 ms of quiet afterward. This costs at least 330 ms of input time after each decision. A real driver may start late or ring longer, so compare measured and scheduled timing before relying on this guard.

## First hardware measurements

- **Band alone.** Save a quiet trial and a separate trial with ordinary hand movements. Count unwanted commands per minute. Then label ten short flexes and ten holds in random order with two seconds between gestures. Count misses, extra commands and swaps by class. Keep a separate trial for checking any threshold changes.
- **Array alone.** Mark sites 1 through 3 in physical order. Present ten sweeps each way in shuffled order without showing the sequence. Log the perceived direction or “unsure” before revealing the answer. Compare spacing and pulse timing one change at a time.
- **Together.** Repeat with the array active and log actual pulse times alongside EMG. Check whether pickup persists beyond the sweep, whether the next intended gesture is missed and whether any sweep triggers another. Compare with the band-only trial.

All thresholds, site counts and timings are starting assumptions. The local reference projects include [wrist EMG recordings documentation](../references/generic-neuromotor-interface/README.md) and [bracelet designs](../references/audio-to-tactile/extras/doc/hardware/index.md). See [the index](LITERATURE.md) if the local clones are absent.

## Offline checks

```sh
uv run --offline pytest -q tests/test_bench.py
uv run --offline ruff check
```

If the default uv cache is read-only, set `export UV_CACHE_DIR=/tmp/discreet-uv` before running uv. The existing audio import smoke test can hang on a headless host. To check the rest of the suite and isolate that test on Linux, run the following commands separately.

```sh
uv run --offline pytest -q -k 'not sounddevice'
JACK_NO_START_SERVER=1 PULSE_SERVER=invalid:disabled timeout 10s uv run --offline pytest -q -k sounddevice
```

Exit code 124 means the audio check timed out. The EMG bench does not use audio.
