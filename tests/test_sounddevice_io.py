from struct import pack

import pytest

from radio_bridge.audio.pipeline import AudioPipeline
from radio_bridge.audio.sounddevice_io import AudioDeviceError, DeviceFormat, sounddevice_endpoints


class SimulatedPortAudio:
    class PortAudioError(Exception):
        pass

    def __init__(self):
        self.checked = []
        self.streams = []
        self.writes = []
        self.failure = None

    def check_input_settings(self, **params):
        self.checked.append(("input", params))
        if self.failure == "unavailable":
            raise self.PortAudioError("missing input")

    def check_output_settings(self, **params):
        self.checked.append(("output", params))
        if self.failure == "unavailable":
            raise self.PortAudioError("missing output")

    def RawInputStream(self, **params):
        return self._stream("input", params)

    def RawOutputStream(self, **params):
        return self._stream("output", params)

    def _stream(self, direction, params):
        backend = self

        class Stream:
            closed = False

            def start(self):
                if backend.failure == "start":
                    raise backend.PortAudioError("start failed")

            def read(self, samples):
                assert samples == params["blocksize"]
                if backend.failure == "input unplugged":
                    raise backend.PortAudioError("disconnected")
                data = pack("=hh", 2000, -1000) if params["channels"] == 2 else pack("=h", 2000)
                if backend.failure == "short input":
                    return data, False
                return data * samples, backend.failure == "input overflow"

            def write(self, data):
                if backend.failure == "output unplugged":
                    raise backend.PortAudioError("disconnected")
                backend.writes.append(data)
                return backend.failure == "output underflow"

            def close(self, *, ignore_errors):
                assert not ignore_errors
                self.closed = True

        stream = Stream()
        self.streams.append((direction, params, stream))
        return stream


@pytest.mark.parametrize("rate, channels, expected", [
    (16000, 1, 2000),
    (48000, 2, 500),
])
def test_explicit_devices_downmix_capture_and_duplicate_playback(rate, channels, expected):
    backend = SimulatedPortAudio()
    source, sink = sounddevice_endpoints(DeviceFormat(3, rate, channels),
                                         DeviceFormat(9, rate, 2), backend=backend)
    assert not backend.streams
    pipeline = AudioPipeline(sink, clock=lambda: 2.0)
    pipeline.start(source)
    assert pipeline.capture() and pipeline.play()
    assert pipeline.diagnostics()["peak"] == expected
    assert backend.writes == [pack("=hh", expected, expected) * (rate // 50)]
    assert [(kind, params["device"], params["samplerate"]) for kind, params in backend.checked] == [
        ("output", 9, rate), ("input", 3, rate)]
    assert all(params["blocksize"] == rate // 50 for _, params, _ in backend.streams)
    pipeline.stop()
    assert all(stream.closed for _, _, stream in backend.streams)


@pytest.mark.parametrize("device, rate, channels", [(-1, 16000, 1), (True, 16000, 1),
                                                      (0, 44100, 1), (0, 16000, 6)])
def test_invalid_device_format(device, rate, channels):
    with pytest.raises(ValueError):
        DeviceFormat(device, rate, channels)


def test_same_device_and_implicit_resampling_are_rejected():
    backend = SimulatedPortAudio()
    with pytest.raises(ValueError, match="separate"):
        sounddevice_endpoints(DeviceFormat(3, 16000, 1), DeviceFormat(3, 16000, 1),
                              backend=backend)
    source, sink = sounddevice_endpoints(DeviceFormat(3, 48000, 1), DeviceFormat(9, 16000, 1),
                                         backend=backend)
    pipeline = AudioPipeline(sink)
    pipeline.start(source)
    assert pipeline.capture()
    with pytest.raises(ValueError, match="exact device sample rate"):
        pipeline.play()
    assert all(stream.closed for _, _, stream in backend.streams)


@pytest.mark.parametrize("failure", ["unavailable", "start", "input overflow",
                                    "input unplugged", "output unplugged",
                                    "output underflow", "short input"])
def test_device_failure_faults_pipeline_and_closes_all_streams(failure):
    backend = SimulatedPortAudio()
    source, sink = sounddevice_endpoints(DeviceFormat(3, 16000, 2), DeviceFormat(9, 16000, 1),
                                         backend=backend)
    pipeline = AudioPipeline(sink)
    backend.failure = failure
    with pytest.raises(AudioDeviceError):
        pipeline.start(source)
        pipeline.capture()
        pipeline.play()
    assert pipeline.diagnostics()["state"] == "fault"
    assert pipeline.diagnostics()["queued"] == 0
    assert all(stream.closed for _, _, stream in backend.streams)
    with pytest.raises(RuntimeError, match="reset"):
        pipeline.start(source)
    backend.failure = None
    pipeline.reset()
    pipeline.start(source)
    assert pipeline.capture() and pipeline.play()
    pipeline.stop()
    assert all(stream.closed for _, _, stream in backend.streams)


@pytest.mark.parametrize("mode, expected_streams", [("tone", ["output"]), ("cable", ["input", "output"])])
def test_manual_check_uses_only_explicit_simulated_devices(monkeypatch, mode, expected_streams):
    import runpy
    import sys
    from pathlib import Path

    backend = SimulatedPortAudio()
    backend.query_devices = lambda index, kind: {"name": f"fake {kind} {index}"}
    monkeypatch.setitem(sys.modules, "sounddevice", backend)
    monkeypatch.setattr("builtins.input", lambda _: "YES")
    script = Path(__file__).resolve().parents[1] / "tools" / "check_native_audio.py"
    monkeypatch.setattr(sys, "argv", [str(script), mode, "--input", "3", "--output", "9"])
    runpy.run_path(str(script), run_name="__main__")
    assert [direction for direction, _, _ in backend.streams] == expected_streams
    assert len(backend.writes) == 100
    assert all(stream.closed for _, _, stream in backend.streams)
