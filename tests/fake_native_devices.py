"""Synthetic PortAudio-compatible devices for local native stream tests."""
from math import sin, pi
from struct import pack, iter_unpack
from threading import Event, Thread
from time import monotonic
from types import SimpleNamespace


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

    def _stream(self, direction, callback, blocksize, channels, **kwargs):
        self._check(direction, channels=channels, **kwargs)
        backend = self
        stop = Event()

        def feed():
            offset = 0
            while not stop.is_set():
                stamp = monotonic()
                timing = SimpleNamespace(currentTime=stamp, inputBufferAdcTime=stamp - .020)
                flags = SimpleNamespace(input_overflow=backend.overflow, output_underflow=backend.underflow)
                if direction == "input":
                    values = []
                    for i in range(blocksize):
                        scale = sin(2 * pi * 1000 * (offset + i) / backend.rate)
                        values.extend(round(gain * scale) for gain in (10000, 2000)[:channels])
                    callback(pack(f"={len(values)}h", *values), blocksize, timing, flags)
                    offset += blocksize
                else:
                    data = bytearray(blocksize * channels * 2)
                    callback(data, blocksize, timing, flags)
                    peak = max(abs(value) for (value,) in iter_unpack("=h", data))
                    backend.playback_peak = max(backend.playback_peak, peak)
                    if peak > 100:
                        backend.non_silent_frames += 1
                stop.wait(.020)

        thread = Thread(target=feed, daemon=True)

        class Stream:
            @property
            def active(self):
                return thread.is_alive()

            def start(self):
                thread.start()

            def close(self, *, ignore_errors):
                stop.set()
                thread.join(1)
                backend.closed += 1

        return Stream()
