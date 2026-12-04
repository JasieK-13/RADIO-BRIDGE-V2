"""Bounded device-to-broker handoff for explicit half-duplex sessions."""
import asyncio
from collections import Counter, deque
from dataclasses import dataclass
from math import log10, sqrt
from threading import Event, Lock, Thread
from time import monotonic
from uuid import uuid4

from .endpoints import Clock
from .resample import StreamingResampler, samples_le
from .voice_adapter import NativeVoiceAdapter

MAX_AGE = .15


class AudioStats:
    def __init__(self):
        self._lock = Lock()
        self._values = Counter(dict(captured=0, played=0, dropped=0, stale=0, underruns=0, overruns=0))
        self._peak = 0
        self._rms = None

    def count(self, key):
        with self._lock:
            self._values[key] += 1

    def measure(self, frame):
        samples = samples_le(frame.data)
        peak = max(map(abs, samples))
        rms = sqrt(sum(sample * sample for sample in samples) / len(samples))
        with self._lock:
            self._peak = peak
            self._rms = 20 * log10(rms / 32768) if rms else None

    def snapshot(self):
        with self._lock:
            return dict(self._values, peak=self._peak, rms_dbfs=self._rms)


class Mailbox:
    def __init__(self, stats, clock=monotonic):
        self._lock = Lock()
        self._frames = deque(maxlen=4)
        self._stats = stats
        self._clock = clock

    def put(self, frame):
        with self._lock:
            if not 0 <= self._clock() - frame.captured_at < MAX_AGE:
                self._stats.count("stale")
                return
            if len(self._frames) == self._frames.maxlen:
                self._stats.count("dropped")
            self._frames.append(frame)

    def take(self):
        with self._lock:
            while self._frames:
                frame = self._frames.popleft()
                if 0 <= self._clock() - frame.captured_at < MAX_AGE:
                    return frame
                self._stats.count("stale")
        return None

    def clear(self):
        with self._lock:
            self._frames.clear()


@dataclass
class WorkerIO:
    direction: str
    session: str
    stop: Event
    frames: Mailbox
    stats: AudioStats
    clock: Clock = monotonic


class NativeGateway:
    """One bounded, explicit send or listen session, owned by the broker loop."""

    def __init__(self, clock=monotonic):
        self.clock = clock
        self._task = self._worker = self._io = None
        self._status = "idle"
        self._error = None
        self._worker_failure = None

    def status(self):
        error = self._error or self._worker_failure
        return dict(state="fault" if error else self._status, error=error,
                    **(self._io.stats.snapshot() if self._io else {}))

    def start(self, broker, peer, direction, endpoint, seconds=30):
        if direction not in ("send", "listen") or type(seconds) is not int or not 1 <= seconds <= 45:
            raise ValueError("Choose send or listen and a duration of 1–45 seconds")
        if (self._task and not self._task.done()) or (self._worker and self._worker.is_alive()):
            raise RuntimeError("Native gateway is already running or the audio driver is still closing")
        adapter = NativeVoiceAdapter(broker, peer, clock=self.clock)
        session = uuid4().hex
        adapter.start(session)
        stats = AudioStats()
        io = WorkerIO(direction, session, Event(), Mailbox(stats, self.clock), stats, self.clock)
        self._io = io
        self._status, self._error, self._worker_failure = direction, None, None
        self._worker = Thread(target=self._work, args=(endpoint, io), daemon=True)
        try:
            self._worker.start()
            self._task = asyncio.create_task(self._relay(adapter, io, seconds))
        except BaseException:
            io.stop.set()
            adapter.stop()
            self._status = "fault"
            raise

    def _work(self, endpoint, io):
        try:
            endpoint.run(io)
            if not io.stop.is_set():
                self._worker_failure = "Audio device worker stopped unexpectedly"
        except Exception as exc:
            self._worker_failure = " · ".join([str(exc) or type(exc).__name__,
                                               *getattr(exc, "__notes__", ())])

    async def _relay(self, adapter, io, seconds):
        deadline = self.clock() + seconds
        tx_started = False
        last_call = None
        try:
            while not io.stop.is_set() and self.clock() < deadline:
                if self._worker_failure:
                    raise RuntimeError(self._worker_failure)
                if io.direction == "send":
                    adapter.check_active()
                    frame = io.frames.take()
                    if frame is not None:
                        if not tx_started:
                            adapter.begin_tx()
                            tx_started = True
                        adapter.write(frame)
                else:
                    for frame in adapter.poll():
                        if frame.session != last_call:
                            io.frames.clear()
                            last_call = frame.session
                        io.frames.put(frame)
                await asyncio.sleep(.005)
            self._status = "stopped"
        except Exception as exc:
            self._status, self._error = "fault", str(exc)
        finally:
            io.stop.set()
            io.frames.clear()
            adapter.stop()

    async def stop(self):
        if self._io:
            self._io.stop.set()
        if self._task:
            await self._task
        if self._worker and self._worker.is_alive():
            await asyncio.to_thread(self._worker.join, .5)
            if self._worker.is_alive():
                self._status, self._error = "fault", "Audio driver is still closing"
