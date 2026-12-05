"""Blocking PortAudio device workers. Broker and device clocks stay separate."""
from contextlib import contextmanager
from math import isfinite
from sys import exception

from .native_gateway import MAX_AGE
from .pcm import FRAME_MS, Frame
from .resample import StreamingResampler
from .sounddevice_io import AudioDeviceError, device_to_mono, mono_to_device

_PERIOD = FRAME_MS / 1000


def _backend_error(direction, phase, error):
    detail = str(error.args[0]) if error.args else str(error)
    if len(error.args) > 1:
        detail += f" [PortAudio {error.args[1]}"
        if len(error.args) > 2:
            detail += f", host {error.args[2]}"
        detail += "]"
    return AudioDeviceError(f"{direction.capitalize()} {phase} failed: {detail}")


@contextmanager
def _blocking_stream(catalog, selection, direction):
    backend = catalog.backend
    fmt = catalog.resolve(selection, direction)
    factory = backend.RawInputStream if direction == "input" else backend.RawOutputStream
    params = fmt.parameters()
    if selection.latency != "default":
        params["latency"] = selection.latency
    try:
        stream = factory(**params, blocksize=fmt.samples)
    except backend.PortAudioError as exc:
        raise _backend_error(direction, "open", exc) from exc
    phase = "start"
    try:
        stream.start()
        phase = "I/O"
        yield stream, fmt
    except backend.PortAudioError as exc:
        raise _backend_error(direction, phase, exc) from exc
    finally:
        previous = exception()
        try:
            stream.close(ignore_errors=False)
        except backend.PortAudioError as exc:
            cleanup_error = _backend_error(direction, "close", exc)
            if previous is None:
                raise cleanup_error from exc
            previous.add_note(str(cleanup_error))


def _checked_latency(stream, direction):
    latency = stream.latency
    if not isfinite(latency) or latency < 0 or latency + _PERIOD >= MAX_AGE:
        raise AudioDeviceError(f"{direction.capitalize()} driver latency leaves no room for the freshness limit")
    return latency


def probe_saved_device(catalog, selection, direction):
    """Start and close an empty stream. No samples are read or written."""
    with _blocking_stream(catalog, selection, direction) as (stream, fmt):
        return f"{fmt.rate} Hz · {fmt.channels} ch · driver latency {_checked_latency(stream, direction) * 1000:.0f} ms"


class LivePortAudio:
    def __init__(self, catalog, selection):
        self.catalog = catalog
        self.selection = selection

    def run(self, io):
        if io.stop.is_set():
            return
        direction = "input" if io.direction == "send" else "output"
        with _blocking_stream(self.catalog, self.selection, direction) as (stream, fmt):
            latency = _checked_latency(stream, direction)
            if direction == "input":
                self._capture(io, stream, fmt, latency)
            else:
                self._play(io, stream, fmt, latency)

    def _capture(self, io, stream, fmt, latency):
        converter = StreamingResampler(fmt.rate, 16000)
        sequence = 0
        checked_at = io.clock()
        discard_backlog = False
        while not io.stop.is_set():
            if not stream.active:
                raise AudioDeviceError("Selected input stream stopped")
            now = io.clock()
            discard_backlog |= now - checked_at >= MAX_AGE
            checked_at = now
            available = stream.read_available
            if available < 0:
                raise AudioDeviceError(f"Input driver returned invalid available frame count: {available}")
            if available < fmt.samples:
                discard_backlog = False
                io.stop.wait(.004)
                continue
            # Estimate the oldest sample conservatively from driver latency and the
            # entire queued block count. A worker stall requires a fresh low watermark.
            captured_at = now - latency - available / fmt.rate
            data, overflow = stream.read(fmt.samples)
            if overflow:
                io.stats.count("overruns")
                raise AudioDeviceError("Audio input overflow")
            if len(data) != fmt.samples * fmt.channels * 2:
                raise AudioDeviceError("Unexpected audio input block size")
            index = sequence
            sequence += 1
            if discard_backlog or not 0 <= io.clock() - captured_at < MAX_AGE:
                io.stats.count("stale")
                continue
            frame = Frame(io.session, index, fmt.rate, device_to_mono(data, fmt.channels), captured_at)
            io.stats.count("captured")
            io.stats.measure(frame)
            io.frames.put(converter.convert(frame))

    def _play(self, io, stream, fmt, latency):
        converter = StreamingResampler(16000, fmt.rate)
        silence = bytes(fmt.samples * fmt.channels * 2)
        capacity = 0
        last_played = None
        while not io.stop.is_set():
            if not stream.active:
                raise AudioDeviceError("Selected output stream stopped")
            now = io.clock()
            available = stream.write_available
            if available < 0:
                raise AudioDeviceError(f"Output driver returned invalid available frame count: {available}")
            capacity = max(capacity, available)
            if available < fmt.samples:
                io.stats.count("device_waits")
                io.stop.wait(.004)
                continue
            # Only the output device decides when it can accept a block. A
            # second periodic wall-clock gate loses writable slots on late wakeup.
            queued_seconds = (capacity - available) / fmt.rate
            item = io.frames.take()
            pcm = silence
            if item is not None:
                pcm = mono_to_device(converter.convert(item).data, fmt.channels)
                projected = io.clock() + latency + queued_seconds
                if not item.is_fresh(projected, MAX_AGE):
                    io.stats.count("stale")
                    pcm, item = silence, None
            if io.stop.is_set():
                return
            underrun = stream.write(pcm)
            empty = item is None and last_played is not None and now - last_played < MAX_AGE
            if underrun:
                io.stats.count("driver_underruns")
            if empty:
                io.stats.count("empty_playout")
            if underrun or empty:
                io.stats.count("underruns")
            if item is not None:
                io.stats.measure(item)
                io.stats.record_playout(projected - item.captured_at)
                last_played = now
