"""Synthetic PortAudio-compatible blocking devices for native stream tests."""
from math import sin, pi
from struct import pack, iter_unpack
from time import monotonic


class FakeDevices:
    class PortAudioError(Exception):
        pass

    def __init__(self, host="Simulated WASAPI", rate=48000, channels=2, playback_clock_ratio=1.0):
        self.host = host
        self.rate = rate
        self.channels = channels
        self.playback_clock_ratio = playback_clock_ratio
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
        self.input_gain = 10000
        self.input_removed = False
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
                self.output_clock = self.next_read
                self.pending = 0.

            @property
            def read_available(self):
                if backend.read_backlog:
                    return backend.read_backlog.pop(0)
                return blocksize if monotonic() >= self.next_read else 0

            @property
            def write_available(self):
                now = monotonic()
                elapsed = now - self.output_clock
                self.output_clock = now
                self.pending = max(0., self.pending - elapsed * backend.rate * backend.playback_clock_ratio)
                return int(blocksize * 2 - self.pending)

            def read(self, frames):
                assert frames == blocksize
                if backend.input_removed:
                    raise backend.PortAudioError("Synthetic device removed")
                values = []
                for i in range(frames):
                    scale = sin(2 * pi * 1000 * (self.offset + i) / backend.rate)
                    values.extend(round(gain * scale) for gain in (backend.input_gain, backend.input_gain / 5)[:channels])
                self.offset += frames
                self.next_read = monotonic() + .020
                backend.read_count += 1
                return pack(f"={len(values)}h", *values), backend.overflow

            def write(self, data):
                assert self.write_available >= blocksize
                self.pending += blocksize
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
