"""Synthetic PortAudio-compatible blocking devices for native stream tests."""
from math import sin, pi
from struct import pack, iter_unpack
from time import monotonic


class FakeDevices:
    class PortAudioError(Exception):
        pass

    def __init__(self, host="Simulated WASAPI", rate=48000, channels=2):
        self.host = host
        self.rate = rate
        self.channels = channels
        self.inventory = [
            dict(name="Synthetic Capture", hostapi=0, max_input_channels=channels, max_output_channels=0),
            dict(name="Synthetic Speakers", hostapi=0, max_input_channels=0, max_output_channels=channels),
        ]
        self.playback_peak = 0
        self.non_silent_frames = 0
        self.closed = 0
        self.overflow = self.underflow = False
        self.start_error = self.close_error = None
        self.read_count = 0
        self.read_backlog = []
        self.opened = []

    def query_hostapis(self):
        return [{"name": self.host}]

    def query_devices(self):
        return self.inventory

    def _check(self, direction, device, samplerate, channels, dtype):
        if (samplerate != self.rate or dtype != "int16" or
                channels > self.inventory[device][f"max_{direction}_channels"]):
            raise self.PortAudioError("Unsupported synthetic format")

    def check_input_settings(self, **kwargs):
        self._check("input", **kwargs)

    def check_output_settings(self, **kwargs):
        self._check("output", **kwargs)

    def RawInputStream(self, **kwargs):
        return self._stream("input", **kwargs)

    def RawOutputStream(self, **kwargs):
        return self._stream("output", **kwargs)

    def _stream(self, direction, blocksize, channels, latency="default", **kwargs):
        self._check(direction, channels=channels, **kwargs)
        self.opened.append((direction, kwargs["device"], latency))
        backend = self

        class Stream:
            active = False
            latency = .04
            offset = 0

            def start(self):
                if backend.start_error:
                    raise backend.PortAudioError(*backend.start_error)
                self.active = True
                self.next_read = monotonic()

            @property
            def read_available(self):
                if backend.read_backlog:
                    return backend.read_backlog.pop(0)
                return blocksize if monotonic() >= self.next_read else 0

            @property
            def write_available(self):
                return blocksize * 2

            def read(self, frames):
                assert frames == blocksize
                values = []
                for i in range(frames):
                    scale = sin(2 * pi * 1000 * (self.offset + i) / backend.rate)
                    values.extend(round(gain * scale) for gain in (10000, 2000)[:channels])
                self.offset += frames
                self.next_read = monotonic() + .020
                backend.read_count += 1
                return pack(f"={len(values)}h", *values), backend.overflow

            def write(self, data):
                peak = max(abs(value) for (value,) in iter_unpack("=h", data))
                backend.playback_peak = max(backend.playback_peak, peak)
                if peak > 100:
                    backend.non_silent_frames += 1
                return backend.underflow

            def close(self, *, ignore_errors):
                assert not ignore_errors
                self.active = False
                backend.closed += 1
                if backend.close_error:
                    raise backend.PortAudioError(*backend.close_error)

        return Stream()
