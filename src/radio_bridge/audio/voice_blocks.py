"""PCM payload conversion at the existing voice boundary."""

from .pcm import FRAME_MS, Frame

RATE = 16000
FRAME_BYTES = RATE * FRAME_MS // 1000 * 2
BLOCK_BYTES = 2 * FRAME_BYTES
MAX_AGE = 0.20


class VoiceBlockAssembler:
    """Pair fresh consecutive frames from one local session at 16 kHz."""

    def __init__(self, session: str):
        self.session = session
        self._pending: Frame | None = None
        self._last_sequence = -1

    def offer(self, frame: Frame, *, now: float) -> bytes | None:
        if frame.session != self.session or frame.rate != RATE:
            raise ValueError("Expected a 16 kHz frame for the current voice session")
        if frame.sequence <= self._last_sequence:
            return None
        self._last_sequence = frame.sequence
        previous = self._pending
        self._pending = None
        if not frame.is_fresh(now, MAX_AGE):
            return None
        if (previous is not None and previous.sequence + 1 == frame.sequence
                and previous.captured_at <= frame.captured_at and previous.is_fresh(now, MAX_AGE)):
            return previous.data + frame.data
        self._pending = frame
        return None


def split_voice_block(data: bytes, session: str, sequence: int, received_at: float) -> tuple[Frame, Frame]:
    """Split an existing voice payload using local receipt time and block sequence."""
    if type(data) is not bytes or len(data) != BLOCK_BYTES:
        raise ValueError("Expected 40 ms mono signed 16-bit little-endian PCM")
    if type(sequence) is not int or sequence < 0:
        raise ValueError("Invalid voice block sequence")
    return (Frame(session, 2 * sequence, RATE, data[:FRAME_BYTES], received_at),
            Frame(session, 2 * sequence + 1, RATE, data[FRAME_BYTES:], received_at))
