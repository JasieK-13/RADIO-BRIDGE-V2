"""Causal, continuous 48/16 kHz conversion for 20 ms mono PCM."""
from array import array
from collections import deque
from math import cos, pi, sin
from sys import byteorder

from .pcm import Frame

RATES = (16000, 48000)
_TAPS = 127
_CUTOFF = 6500 / 48000


def _coefficients():
    centre = (_TAPS - 1) // 2
    coefficients = []
    for i in range(_TAPS):
        n = i - centre
        sinc = sin(2 * pi * _CUTOFF * n) / (pi * n) if n else 2 * _CUTOFF
        window = .42 - .5 * cos(2 * pi * i / (_TAPS - 1)) + .08 * cos(4 * pi * i / (_TAPS - 1))
        coefficients.append(sinc * window)
    gain = sum(coefficients)
    return tuple(v / gain for v in coefficients)


_FILTER = _coefficients()
_PHASES = tuple(tuple(3 * c for c in _FILTER[phase::3]) for phase in range(3))


def samples_le(data):
    samples = array("h")
    samples.frombytes(data)
    if byteorder != "little":
        samples.byteswap()
    return samples


def encode_le(samples):
    pcm = array("h", samples)
    if byteorder != "little":
        pcm.byteswap()
    return pcm.tobytes()


class StreamingResampler:
    """One filter history per stream. Conversion preserves local frame metadata."""

    def __init__(self, source_rate, target_rate):
        if source_rate not in RATES or target_rate not in RATES:
            raise ValueError("Supported rates are 16000 and 48000 Hz")
        self.source_rate = source_rate
        self.target_rate = target_rate
        self._size = _TAPS if source_rate == 48000 else len(_PHASES[0])
        self._history = deque(maxlen=self._size)
        self._previous = None

    def convert(self, frame):
        if frame.rate != self.source_rate:
            raise ValueError("Unexpected PCM sample rate")
        if self.source_rate == self.target_rate:
            return frame
        if self._previous != (frame.session, frame.sequence - 1):
            self._history.clear()
            self._history.extend([0] * self._size)
        self._previous = frame.session, frame.sequence
        result = []
        for i, value in enumerate(samples_le(frame.data)):
            self._history.appendleft(value)
            if self.source_rate == 16000:
                result.extend(self._sample(phase) for phase in _PHASES)
            elif i % 3 == 0:
                result.append(self._sample(_FILTER))
        return Frame(frame.session, frame.sequence, self.target_rate, encode_le(result), frame.captured_at)

    def _sample(self, coefficients):
        value = round(sum(c * x for c, x in zip(coefficients, self._history)))
        return min(32767, max(-32768, value))
