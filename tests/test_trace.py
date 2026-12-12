import numpy as np
import pytest

from discreet_comms.haptics.trace import analyze


def wave(sites=(2,), tail=125):
    t = np.arange(-200, 450, 0.25)
    gpio = np.zeros((len(t), 3))
    for index, site in enumerate(sites):
        gpio[(t >= 100 * index) & (t < 100 * index + 80), site - 1] = 1
    vm = np.where(gpio.any(axis=1), 3.15, 3.3)
    noise = np.random.default_rng(8).normal(0, 0.02, len(t))
    motion = (
        1.8 + noise + np.where((t >= 20) & (t < tail), np.sin(t * 2 * np.pi * 0.15), 0)
    )
    return np.column_stack([t / 1000, gpio, vm, motion])


def export(tmp_path, values, *, volts=False):
    path = tmp_path / "capture.csv"
    pins = ("d9_v", "d10_v", "d11_v") if volts else ("d9", "d10", "d11")
    header = ",".join(("time_s", *pins, "vm_v", "vibration")[: values.shape[1]])
    np.savetxt(path, values, delimiter=",", header=header, comments="", fmt="%.9f")
    return path


def test_mechanical_trace(tmp_path):
    trace = analyze(export(tmp_path, wave()), "2")
    assert trace.rail == (3.15, 3.3)
    assert trace.pulses[0].end_ms == pytest.approx(80)
    assert trace.motion.onset_ms == 20 and trace.motion.end_ms == 130
    assert "Residual vibration" in trace.report()
    short = analyze(export(tmp_path, wave(tail=85)), "2")
    assert "Residual vibration" not in short.report()


@pytest.mark.parametrize("sites,cue", [((1, 2, 3), "forward"), ((3, 2, 1), "reverse")])
def test_scope_or_logic_levels(tmp_path, sites, cue):
    values = wave(sites)
    result = analyze(export(tmp_path, values[:, :4]), cue)
    assert result.motion is result.rail is None
    assert [x.site for x in result.pulses] == list(sites)
    assert "No mechanical measurement" in result.report()
    values[:, 1:4] *= 3.3
    assert analyze(export(tmp_path, values[:, :5], volts=True), cue).rail == (3.15, 3.3)
    with pytest.raises(ValueError, match="binary"):
        analyze(export(tmp_path, values[:, :4]), cue)
    with pytest.raises(ValueError, match="one site"):
        analyze(export(tmp_path, values, volts=True), cue)


@pytest.mark.parametrize(
    "fault,reason",
    [
        ("dead", "sustained"),
        ("stuck", "settle"),
        ("overlap", "Simultaneous"),
        ("missing", "pulse count"),
        ("swapped", "order"),
        ("late", "timing"),
        ("sag", "VM"),
        ("spike", "VM"),
        ("glitch", "pulse count"),
        ("gap", "gap-free"),
        ("invalid", "non-finite"),
        ("no-baseline", "150 ms"),
        ("stuck-pin", "begin and end"),
        ("sensor", "noise floor"),
    ],
)
def test_detection_faults(tmp_path, fault, reason):
    values = wave()
    if fault == "dead":
        values = wave(tail=0)
    elif fault == "stuck":
        values = wave(tail=420)
    elif fault == "overlap":
        values[900, 1] = 1
    elif fault == "missing":
        values[:, 2] = 0
    elif fault == "swapped":
        values = wave((3,))
    elif fault == "late":
        values[1120:1200, 2] = 1
    elif fault == "sag":
        values[830, 4] = 2.9
    elif fault == "spike":
        values[990, 4] = 4.0
    elif fault == "glitch":
        values[900, 2] = 0
    elif fault == "gap":
        values = np.delete(values, 500, axis=0)
    elif fault == "invalid":
        values[600, 0] = np.nan
    elif fault == "no-baseline":
        values = values[500:]
    elif fault == "stuck-pin":
        values[-1, 1] = 1
    elif fault == "sensor":
        values[:, 5] = 0
    with pytest.raises(ValueError, match=reason):
        analyze(export(tmp_path, values), "2")
