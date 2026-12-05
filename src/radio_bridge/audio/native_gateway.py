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
        self._values = Counter(dict(
            captured=0, played=0, dropped=0, stale=0, underruns=0, overruns=0,
            queue_admitted=0, queue_dequeued=0, queue_evicted=0, queue_stale=0,
            queue_stale_admission=0, queue_stale_expired=0,
            queue_shutdown_cleared=0, queue_shutdown_rejected=0, queue_call_cleared=0,
            queue_depth=0, queue_peak=0, driver_underruns=0, empty_playout=0,
            device_waits=0,
        ))
        self._peak = 0
        self._rms = None
        self._playout_age = self._playout_max_age = None

    def count(self, key, amount=1):
        with self._lock:
            self._values[key] += amount

    def queue_event(self, key, depth, amount=1):
        with self._lock:
            self._values[key] += amount
            self._values["queue_depth"] = depth
            self._values["queue_peak"] = max(self._values["queue_peak"], depth)
            if key == "queue_evicted":
                self._values["dropped"] += amount
            elif key in ("queue_stale_admission", "queue_stale_expired"):
                self._values["queue_stale"] += amount
                self._values["stale"] += amount

    def record_playout(self, projected_age):
        with self._lock:
            self._values["played"] += 1
            self._playout_age = round(projected_age * 1000, 2)
            self._playout_max_age = max(self._playout_max_age or 0, self._playout_age)

    def measure(self, frame):
        samples = samples_le(frame.data)
        peak = max(map(abs, samples))
        rms = sqrt(sum(sample * sample for sample in samples) / len(samples))
        with self._lock:
            self._peak = peak
            self._rms = 20 * log10(rms / 32768) if rms else None

    def snapshot(self):
        with self._lock:
            return dict(self._values, peak=self._peak, rms_dbfs=self._rms,
                        playout_age_ms=self._playout_age, playout_max_age_ms=self._playout_max_age)


class Mailbox:
    def __init__(self, stats, clock=monotonic):
        self._lock = Lock()
        self._frames = deque(maxlen=4)
        self._closed = False
        self._stats = stats
        self._clock = clock

    def put(self, frame):
        with self._lock:
            if self._closed:
                self._stats.queue_event("queue_shutdown_rejected", 0)
                return
            if not 0 <= self._clock() - frame.captured_at < MAX_AGE:
                self._stats.queue_event("queue_stale_admission", len(self._frames))
                return
            if len(self._frames) == self._frames.maxlen:
                self._stats.queue_event("queue_evicted", len(self._frames))
            self._frames.append(frame)
            self._stats.queue_event("queue_admitted", len(self._frames))

    def take(self):
        with self._lock:
            while self._frames:
                frame = self._frames.popleft()
                if 0 <= self._clock() - frame.captured_at < MAX_AGE:
                    self._stats.queue_event("queue_dequeued", len(self._frames))
                    return frame
                self._stats.queue_event("queue_stale_expired", len(self._frames))
        return None

    def clear(self, *, shutdown=False):
        with self._lock:
            count = len(self._frames)
            self._frames.clear()
            self._closed |= shutdown
            event = "queue_shutdown_cleared" if shutdown else "queue_call_cleared"
            self._stats.queue_event(event, 0, count)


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
            io.frames.clear(shutdown=True)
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
