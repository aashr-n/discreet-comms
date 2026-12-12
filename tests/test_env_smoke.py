import importlib
import inspect


def test_core_dependencies_importable() -> None:
    for mod in (
        "bleak",
        "numpy",
        "scipy",
        "neurokit2",
        "sklearn",
        "serial",
        "pydantic",
        "typer",
        "rich",
    ):
        importlib.import_module(mod)


def test_sounddevice_import_or_headless_portaudio() -> None:
    try:
        importlib.import_module("sounddevice")
    except Exception as exc:
        # Headless VMs (like otter-vnic) have no audio daemon/hardware.
        if type(exc).__name__ != "PortAudioError":
            raise


def test_emg_simulation_and_process() -> None:
    import neurokit2 as nk

    sig = inspect.signature(nk.emg_simulate)
    kwargs = {"duration": 2, "sampling_rate": 1000}
    if "burst_number" in sig.parameters:
        kwargs["burst_number"] = 2
    emg = nk.emg_simulate(**kwargs)
    signals, _ = nk.emg_process(emg, sampling_rate=1000)
    assert "EMG_Amplitude" in signals.columns
    assert len(signals) == 2000
