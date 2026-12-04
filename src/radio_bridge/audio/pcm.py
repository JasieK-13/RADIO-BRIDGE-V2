"""Local receive/playback contract; not a wire protocol."""
from dataclasses import dataclass, field
from collections import deque
from math import isfinite
from threading import Lock
from time import monotonic
import wave

RATES = (8000, 16000, 48000)
FRAME_MS = 20

@dataclass(frozen=True)
class Frame:
    session: str
    sequence: int
    rate: int
    data: bytes
    captured_at: float = field(default_factory=monotonic)

    def __post_init__(self):
        if not isinstance(self.session, str) or not 1 <= len(self.session) <= 64:
            raise ValueError("Invalid session")
        if type(self.sequence) is not int or self.sequence < 0:
            raise ValueError("Invalid sequence")
        if type(self.rate) is not int or self.rate not in RATES:
            raise ValueError("Unsupported sample rate")
        if type(self.data) is not bytes or len(self.data) != self.rate * FRAME_MS // 1000 * 2:
            raise ValueError("Expected 20 ms mono signed 16-bit little-endian PCM")
        if type(self.captured_at) not in (int, float) or not isfinite(self.captured_at) or self.captured_at < 0:
            raise ValueError("Expected a local monotonic timestamp")

    def is_fresh(self, now, max_age):
        return 0 <= now - self.captured_at < max_age

def read_wav(path, session, *, clock=monotonic):
    """Stream an explicitly selected local PCM WAV; pad only the final partial frame."""
    with wave.open(str(path), "rb") as source:
        rate = source.getframerate()
        if source.getnchannels() != 1 or source.getsampwidth() != 2 or rate not in RATES:
            raise ValueError("Expected mono 16-bit PCM WAV at 8, 16 or 48 kHz")
        samples = rate * FRAME_MS // 1000
        remaining = source.getnframes()
        sequence = 0
        while remaining:
            count = min(samples, remaining)
            data = source.readframes(count)
            if len(data) != count * 2:
                raise ValueError("Truncated PCM WAV")
            yield Frame(session, sequence, rate, data.ljust(samples * 2, b"\0"), clock())
            sequence += 1
            remaining -= count

class FrameBuffer:
    """Bounded FIFO for one local session; drop oldest on overflow.
    A caller must reset on disconnect or new call. Not a jitter buffer.
    """
    def __init__(self, capacity=10):
        if type(capacity) is not int or not 1 <= capacity <= 100:
            raise ValueError("Capacity must be 1–100 frames")
        self.capacity = capacity
        self._lock = Lock()
        self._queue = deque()
        self._session = None
        self._rate = None
        self._last = -1
        self._dropped = 0

    def push(self, frame):
        if not isinstance(frame, Frame):
            raise TypeError("Expected Frame")
        with self._lock:
            if self._session is None:
                self._session, self._rate = frame.session, frame.rate
            if frame.session != self._session or frame.rate != self._rate:
                raise ValueError("Reset before switching session or format")
            if frame.sequence <= self._last:
                return False
            if len(self._queue) == self.capacity:
                self._queue.popleft()
                self._dropped += 1
            self._queue.append(frame)
            self._last = frame.sequence
            return True

    def pop(self):
        with self._lock:
            return self._queue.popleft() if self._queue else None

    def reset(self):
        with self._lock:
            self._queue.clear()
            self._session = self._rate = None
            self._last = -1
            self._dropped = 0

    def status(self):
        with self._lock:
            return {"queued": len(self._queue), "dropped": self._dropped}
