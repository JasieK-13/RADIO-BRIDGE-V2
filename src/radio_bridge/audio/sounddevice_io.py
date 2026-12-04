"""Explicit local PortAudio streams, with no broker or hardware discovery side effects."""
from array import array
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import count
from sys import byteorder

from .endpoints import Clock
from .pcm import FRAME_MS, Frame

DEVICE_RATES = (16000, 48000)


class AudioDeviceError(RuntimeError):
    """Unavailable device, stream discontinuity, or invalid device data."""


@dataclass(frozen=True)
class DeviceFormat:
    device: int
    rate: int
    channels: int

    def __post_init__(self):
        if type(self.device) is not int or self.device < 0:
            raise ValueError("Select an explicit device index")
        if type(self.rate) is not int or self.rate not in DEVICE_RATES:
            raise ValueError("Select 16000 or 48000 Hz")
        if type(self.channels) is not int or self.channels not in (1, 2):
            raise ValueError("Select mono or stereo")

    @property
    def samples(self) -> int:
        return self.rate * FRAME_MS // 1000

    def parameters(self) -> dict:
        return dict(device=self.device, samplerate=self.rate, channels=self.channels, dtype="int16")


@contextmanager
def _stream(backend, check, create, format):
    params = format.parameters()
    try:
        check(**params)
        opened = create(**params, blocksize=format.samples)
        try:
            opened.start()
            yield opened
        finally:
            opened.close(ignore_errors=False)
    except backend.PortAudioError as exc:
        raise AudioDeviceError("Selected audio stream is unavailable or disconnected") from exc


class SoundDeviceSource:
    """Blocking source for a dedicated audio worker. One 20 ms block per read."""

    def __init__(self, backend, format: DeviceFormat):
        self._backend, self._format = backend, format

    def open(self, session: str, clock: Clock):
        backend, fmt = self._backend, self._format
        with _stream(backend, backend.check_input_settings, backend.RawInputStream, fmt) as stream:
            for sequence in count():
                captured_at = clock()
                data, overflow = stream.read(fmt.samples)
                if overflow:
                    raise AudioDeviceError("Audio input overflow")
                if len(data) != fmt.samples * fmt.channels * 2:
                    raise AudioDeviceError("Incomplete audio input block")

                samples = array("h")
                samples.frombytes(data)
                if fmt.channels == 2:
                    interleaved = iter(samples)
                    samples = array("h", ((left + right) // 2 for left, right in
                                          zip(interleaved, interleaved)))
                if byteorder != "little":
                    samples.byteswap()
                yield Frame(session, sequence, fmt.rate, samples.tobytes(), captured_at)


class SoundDeviceSink:
    """Blocking output for a dedicated audio worker. No resampling or feedback."""

    def __init__(self, backend, format: DeviceFormat):
        self._backend, self._format = backend, format
        self._context = self._stream = self._session = None

    def start(self, session: str) -> None:
        if self._stream is not None:
            raise RuntimeError("Audio output already started")
        backend = self._backend
        context = _stream(backend, backend.check_output_settings, backend.RawOutputStream, self._format)
        self._stream = context.__enter__()
        self._context, self._session = context, session

    def write(self, frame: Frame) -> None:
        if self._stream is None or frame.session != self._session or frame.rate != self._format.rate:
            raise ValueError("Expected the active output session and exact device sample rate")
        data = frame.data
        if self._format.channels == 2 or byteorder != "little":
            samples = array("h")
            samples.frombytes(data)
            if byteorder != "little":
                samples.byteswap()
            if self._format.channels == 2:
                samples = array("h", (value for sample in samples for value in (sample, sample)))
            data = samples.tobytes()
        try:
            if self._stream.write(data):
                raise AudioDeviceError("Audio output underflow")
        except self._backend.PortAudioError as exc:
            raise AudioDeviceError("Selected audio output disconnected") from exc

    def stop(self) -> None:
        context = self._context
        self._context = self._stream = self._session = None
        if context is not None:
            context.__exit__(None, None, None)


def sounddevice_endpoints(input_format: DeviceFormat, output_format: DeviceFormat, *, backend=None):
    """Construct explicitly selected endpoints. Never use the default audio devices."""
    if input_format.device == output_format.device:
        raise ValueError("Select separate input and output devices")
    if backend is None:
        try:
            import sounddevice as backend
        except (ImportError, OSError) as exc:
            raise AudioDeviceError("Optional sounddevice/PortAudio backend is unavailable") from exc
    return SoundDeviceSource(backend, input_format), SoundDeviceSink(backend, output_format)
