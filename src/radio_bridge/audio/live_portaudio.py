"""PortAudio callbacks move bounded payloads. DSP runs in the device worker."""
from dataclasses import dataclass

from .native_gateway import MAX_AGE, Mailbox
from .pcm import Frame
from .resample import StreamingResampler
from .sounddevice_io import AudioDeviceError, device_to_mono, mono_to_device


@dataclass(frozen=True)
class DeviceBlock:
    sequence: int
    captured_at: float
    data: bytes


class LivePortAudio:
    def __init__(self, catalog, selection):
        self.catalog = catalog
        self.selection = selection

    def run(self, io):
        capture = io.direction == "send"
        direction = "input" if capture else "output"
        fmt = self.catalog.resolve(self.selection, direction)
        backend = self.catalog.backend
        if io.stop.is_set():
            return
        device = Mailbox(io.stats, io.clock)
        size = fmt.samples * fmt.channels * 2
        silence = bytes(size)
        failure = None
        index = 0
        last_played = None

        def input_callback(data, frames, timing, status):
            nonlocal index, failure
            if io.stop.is_set():
                return
            if status.input_overflow:
                io.stats.count("overruns")
                failure = "Audio input overflow"
                return
            if failure is not None:
                return
            if frames != fmt.samples or len(data) != size:
                failure = "Unexpected audio input block size"
                return
            sequence = index
            index += 1
            # PortAudio's two timestamps share its clock. Only their age is transferred.
            if timing.inputBufferAdcTime <= 0 or timing.currentTime <= 0:
                failure = "Audio input backend did not supply a capture timestamp"
                return
            age = timing.currentTime - timing.inputBufferAdcTime
            device.put(DeviceBlock(sequence, io.clock() - age, bytes(data)))

        def output_callback(data, frames, timing, status):
            nonlocal failure, last_played
            if frames != fmt.samples or len(data) != size:
                data[:] = bytes(len(data))
                failure = "Unexpected audio output block size"
                return
            if io.stop.is_set() or failure is not None:
                data[:] = silence
                return
            if status.output_underflow:
                io.stats.count("underruns")
            block = device.take()
            if block is None:
                data[:] = silence
                if not status.output_underflow and last_played is not None and io.clock() - last_played < MAX_AGE:
                    io.stats.count("underruns")
                return
            data[:] = block.data
            last_played = io.clock()
            io.stats.count("played")

        stream_type = backend.RawInputStream if capture else backend.RawOutputStream
        callback = input_callback if capture else output_callback
        source_rate, target_rate = (fmt.rate, 16000) if capture else (16000, fmt.rate)
        converter = StreamingResampler(source_rate, target_rate)
        call = None
        try:
            stream = stream_type(**fmt.parameters(), blocksize=fmt.samples, callback=callback)
            try:
                stream.start()
                while not io.stop.is_set():
                    if failure is not None:
                        raise AudioDeviceError(failure)
                    if not stream.active:
                        raise AudioDeviceError("Selected audio device stopped or disconnected")
                    item = device.take() if capture else io.frames.take()
                    if item is None:
                        io.stop.wait(.004)
                        continue
                    if capture:
                        frame = Frame(io.session, item.sequence, fmt.rate,
                                      device_to_mono(item.data, fmt.channels), item.captured_at)
                        io.stats.count("captured")
                        io.stats.measure(frame)
                        io.frames.put(converter.convert(frame))
                    else:
                        if item.session != call:
                            device.clear()
                            call = item.session
                        io.stats.measure(item)
                        frame = converter.convert(item)
                        device.put(DeviceBlock(frame.sequence, frame.captured_at,
                                               mono_to_device(frame.data, fmt.channels)))
            finally:
                device.clear()
                stream.close(ignore_errors=False)
        except backend.PortAudioError as exc:
            raise AudioDeviceError("Selected audio device is unavailable or disconnected") from exc
