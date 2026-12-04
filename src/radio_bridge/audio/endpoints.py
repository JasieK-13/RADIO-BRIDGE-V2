"""Source and sink contracts for device adapters and isolated audio fixtures."""
from collections import deque
from math import pi, sin
from pathlib import Path
from struct import pack
from typing import Callable, Generator, Protocol

from .pcm import FRAME_MS, RATES, Frame, read_wav

Clock = Callable[[], float]


class AudioSource(Protocol):
    def open(self, session: str, clock: Clock) -> Generator[Frame, None, None]:
        """Return a closable stream. Stamp samples with the supplied local clock."""


class AudioSink(Protocol):
    def start(self, session: str) -> None:
        """Prepare the sink explicitly for this session."""

    def write(self, frame: Frame) -> None:
        """Consume one frame within the caller's time budget."""

    def stop(self) -> None:
        """Release resources and discard queued audio, even after a partial start."""


class WavSource:
    def __init__(self, path: Path):
        self.path = path

    def open(self, session: str, clock: Clock) -> Generator[Frame, None, None]:
        return read_wav(self.path, session, clock=clock)


class ToneSource:
    def __init__(self, frames: int, *, rate: int = 16000):
        if type(frames) is not int or frames < 0 or type(rate) is not int or rate not in RATES:
            raise ValueError("Expected a nonnegative frame count and supported sample rate")
        self.frames = frames
        self.rate = rate

    def open(self, session: str, clock: Clock) -> Generator[Frame, None, None]:
        samples = self.rate * FRAME_MS // 1000
        for seq in range(self.frames):
            pcm = pack(f"<{samples}h", *(
                round(4096 * sin(2 * pi * 440 * (seq * samples + i) / self.rate))
                for i in range(samples)
            ))
            yield Frame(session, seq, self.rate, pcm, clock())


class SimulatedSink:
    """Bounded in-memory playback fixture. Stop discards all PCM."""

    def __init__(self, capacity: int = 10):
        if type(capacity) is not int or not 1 <= capacity <= 100:
            raise ValueError("Capacity must be 1–100 frames")
        self._recent: deque[Frame] = deque(maxlen=capacity)
        self._session: str | None = None

    def start(self, session: str) -> None:
        self._recent.clear()
        self._session = session

    def write(self, frame: Frame) -> None:
        if frame.session != self._session:
            raise ValueError("Frame does not belong to the active sink session")
        self._recent.append(frame)

    def stop(self) -> None:
        self._session = None
        self._recent.clear()

    def recent(self) -> tuple[Frame, ...]:
        return tuple(self._recent)
