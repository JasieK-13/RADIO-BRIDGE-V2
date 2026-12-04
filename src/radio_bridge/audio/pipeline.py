"""Caller-driven audio lifecycle. All operations run on one owner thread."""
from contextlib import ExitStack
from math import log10, sqrt
from struct import iter_unpack
from threading import get_ident
from time import monotonic
from uuid import uuid4

from .endpoints import AudioSink, AudioSource, Clock
from .pcm import Frame, FrameBuffer


class AudioPipeline:
    """One explicit source/sink run with bounded capture and playout.

    The caller schedules capture and playout. End of source permits the caller
    to drain fresh frames before stopping. Fault, stop or reset drops the queue.
    """

    def __init__(self, sink: AudioSink, *, capacity: int = 5, max_age: float = .15,
                 clock: Clock = monotonic):
        if not 0 < max_age <= .2:
            raise ValueError("Maximum frame age must be in (0, .2] seconds")
        self._sink = sink
        self._queue = FrameBuffer(capacity)
        self._max_age = max_age
        self._clock = clock
        self._owner = get_ident()
        self._resources = ExitStack()
        self._frames = None
        self._state = "stopped"
        self._session = None
        self._clear_diagnostics()

    def _clear_diagnostics(self):
        self._captured = self._played = self._stale = self._rejected = self._overflow = 0
        self._peak = 0
        self._rms_dbfs = None
        self._exhausted = False
        self._error = None

    def _check_owner(self) -> None:
        if get_ident() != self._owner:
            raise RuntimeError("AudioPipeline must be used on its owner thread")

    def start(self, source: AudioSource) -> str:
        self._check_owner()
        if self._state != "stopped":
            raise RuntimeError("Stop an active run or reset a fault before starting")
        self._clear_diagnostics()
        self._session = uuid4().hex
        self._resources.callback(self._sink.stop)
        try:
            self._sink.start(self._session)
            self._frames = source.open(self._session, self._clock)
            self._resources.callback(self._frames.close)
        except BaseException as exc:
            self._fault(exc)
            raise
        self._state = "running"
        return self._session

    def capture(self) -> bool:
        """Pull up to one frame. False means stopped or source exhausted."""
        self._check_owner()
        if self._state != "running" or self._exhausted:
            return False
        try:
            frame = next(self._frames)
            self._captured += 1
            if not isinstance(frame, Frame) or frame.session != self._session:
                raise ValueError("Expected a frame from the current source session")
            if not frame.is_fresh(self._clock(), self._max_age):
                self._stale += 1
            elif not self._queue.push(frame):
                self._rejected += 1
        except StopIteration:
            self._exhausted = True
            return False
        except BaseException as exc:
            self._fault(exc)
            raise
        return True

    def play(self) -> bool:
        """Write at most one fresh frame and update local level diagnostics."""
        self._check_owner()
        if self._state != "running":
            return False
        try:
            while (frame := self._queue.pop()) is not None:
                if frame.is_fresh(self._clock(), self._max_age):
                    self._sink.write(frame)
                    self._measure(frame)
                    self._played += 1
                    return True
                self._stale += 1
        except BaseException as exc:
            self._fault(exc)
            raise
        return False

    def _measure(self, frame: Frame) -> None:
        # Adapted from the local capture bench. Abs(-32768) is full scale.
        samples = [sample for (sample,) in iter_unpack("<h", frame.data)]
        self._peak = max(abs(sample) for sample in samples)
        rms = sqrt(sum(sample * sample for sample in samples) / len(samples))
        self._rms_dbfs = 20 * log10(rms / 32768) if rms else None

    def _shutdown(self) -> None:
        self._overflow += self._queue.status()["dropped"]
        self._queue.reset()
        self._frames = None
        self._session = None
        self._resources.close()

    def _fault(self, error: BaseException) -> None:
        self._state = "fault"
        self._error = type(error).__name__
        try:
            self._shutdown()
        except BaseException as cleanup_error:
            error.add_note(f"Audio cleanup also failed: {type(cleanup_error).__name__}")

    def stop(self) -> None:
        self._check_owner()
        if self._state != "running":
            return
        self._state = "stopped"
        try:
            self._shutdown()
        except BaseException as exc:
            self._state = "fault"
            self._error = type(exc).__name__
            raise

    def reset(self) -> None:
        self.stop()
        self._state = "stopped"
        self._clear_diagnostics()

    def diagnostics(self) -> dict:
        """Local snapshot for a future activity adapter without PCM or device names."""
        self._check_owner()
        buffer = self._queue.status()
        return dict(state=self._state, captured=self._captured, played=self._played,
                    queued=buffer["queued"], overflow=self._overflow + buffer["dropped"],
                    stale=self._stale, rejected=self._rejected, exhausted=self._exhausted,
                    peak=self._peak, rms_dbfs=self._rms_dbfs, error=self._error)
