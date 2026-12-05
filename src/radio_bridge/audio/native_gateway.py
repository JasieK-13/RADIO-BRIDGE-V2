"""Bounded device-to-broker handoff for explicit half-duplex sessions."""
import asyncio
from collections import Counter, deque
from dataclasses import dataclass
from math import log10, sqrt
from threading import Event, Lock, Thread
from time import monotonic
from uuid import uuid4

from .endpoints import Clock, ToneSource
from .resample import samples_le
from .squelch import Squelch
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
        self._measured_at = None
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
            self._measured_at = frame.captured_at

    def snapshot(self):
        with self._lock:
            return dict(self._values, peak=self._peak, rms_dbfs=self._rms, measured_at=self._measured_at,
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
    """Manual and explicitly armed audio operations, owned by the broker loop."""

    def __init__(self, clock=monotonic, on_state=None):
        self.clock, self._on_state = clock, on_state
        self._task = self._worker = self._io = None
        self._status = "idle"
        self._error = self._worker_failure = self._mode = self._peer = None
        self._last_event = float("-inf")

    def active(self):
        return bool((self._task and not self._task.done()) or (self._worker and self._worker.is_alive()))

    def _state(self, state):
        if state == self._status:
            return
        self._status = state
        now = self.clock()
        if self._on_state and (state in ("fault", "stopped") or now - self._last_event >= 1):
            self._last_event = now
            self._on_state(state)

    def status(self):
        error = self._error or self._worker_failure
        stats = self._io.stats.snapshot() if self._io else {}
        stamp = stats.pop("measured_at", None)
        return dict(state="fault" if error else self._status, error=error,
                    active=self.active(), mode=self._mode, peer=self._peer,
                    level_live=stamp is not None and self.active() and 0 <= self.clock() - stamp < MAX_AGE,
                    **stats)

    def _prepare(self, direction, mode, peer=None):
        if self.active():
            raise RuntimeError("Native gateway is already running or the audio driver is still closing")
        stats = AudioStats()
        self._mode, self._peer = mode, peer
        self._io = WorkerIO(direction, uuid4().hex, Event(), Mailbox(stats, self.clock), stats, self.clock)
        self._error = self._worker_failure = self._worker = None
        return self._io

    def _start_worker(self, endpoint, io):
        self._worker = Thread(target=self._work, args=(endpoint, io), daemon=True)
        self._worker.start()

    def start(self, broker, peer, direction, endpoint, seconds=30):
        if direction not in ("send", "listen") or type(seconds) is not int or not 1 <= seconds <= 45:
            raise ValueError("Choose send or listen and a duration of 1–45 seconds")
        io = self._prepare(direction, direction, peer)
        adapter = NativeVoiceAdapter(broker, peer, clock=self.clock)
        adapter.start(io.session)
        try:
            self._state(direction)
            self._start_worker(endpoint, io)
            self._task = asyncio.create_task(self._relay(adapter, io, seconds))
        except BaseException:
            self._close_io(io)
            adapter.stop()
            self._state("fault")
            raise

    def arm(self, broker, peer, direction, endpoint, settings):
        if direction not in ("forward", "receive"):
            raise ValueError("Choose automatic forward or receive")
        link = broker.route(peer, None)
        if link is None:
            raise ValueError("Choose a connected, verified direct peer")
        io = self._prepare("send" if direction == "forward" else "listen", direction, peer)
        self._state("monitoring")
        self._task = asyncio.create_task(self._armed(broker, peer, link, direction, endpoint, io, settings))

    def preview(self, endpoint, mode):
        if mode not in ("meter", "tone"):
            raise ValueError("Choose input meter or output tone")
        io = self._prepare("send" if mode == "meter" else "listen", mode)
        self._state("monitoring" if mode == "meter" else "tone")
        self._task = asyncio.create_task(self._preview(endpoint, io, mode))

    async def _preview(self, endpoint, io, mode):
        try:
            self._start_worker(endpoint, io)
            if mode == "meter":
                deadline = self.clock() + 15
                while not io.stop.is_set() and self.clock() < deadline:
                    self._check_worker()
                    io.frames.take()
                    await asyncio.sleep(.01)
            else:
                for frame in ToneSource(100).open(io.session, self.clock):
                    if io.stop.is_set():
                        break
                    self._check_worker()
                    io.frames.put(frame)
                    await asyncio.sleep(.020)
            self._state("stopped")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._close_io(io)

    def _work(self, endpoint, io):
        try:
            endpoint.run(io)
            if not io.stop.is_set():
                self._worker_failure = "Audio device worker stopped unexpectedly"
        except Exception as exc:
            self._worker_failure = " · ".join([str(exc) or type(exc).__name__,
                                               *getattr(exc, "__notes__", ())])

    def _check_worker(self):
        if self._worker_failure:
            raise RuntimeError(self._worker_failure)

    def _fail(self, exc):
        self._error = str(exc) or type(exc).__name__
        self._state("fault")

    @staticmethod
    def _close_io(io):
        io.stop.set()
        io.frames.clear(shutdown=True)

    @staticmethod
    def _receive(adapter, io, call):
        frames = adapter.poll()
        for frame in frames:
            if frame.session != call:
                io.frames.clear()
                call = frame.session
            io.frames.put(frame)
        return call, bool(frames)

    def _acquire(self, broker, peer, session):
        candidate = NativeVoiceAdapter(broker, peer, clock=self.clock)
        try:
            candidate.start(session)
        except RuntimeError:
            self._state("busy")
            return None
        return candidate

    async def _armed(self, broker, peer, link, direction, endpoint, io, settings):
        adapter = None
        gate = Squelch(settings)
        burst_until = last_rx = retry = float("-inf")
        call = None
        forward = direction == "forward"
        try:
            if forward:
                self._start_worker(endpoint, io)
            while not io.stop.is_set():
                self._check_worker()
                if broker.route(peer, None) is not link:
                    raise ConnectionError("Verified peer disconnected; rearm explicitly")
                now = self.clock()
                if forward:
                    expired = gate.expire(now)
                    if adapter and (now >= burst_until or expired):
                        if now >= burst_until:
                            gate.require_quiet()
                        adapter.stop()
                        adapter = None
                    frame = io.frames.take()
                    if frame is not None:
                        gate.feed(frame)
                    gate.expire(now)
                    if frame is not None and gate.open and adapter is None and now >= retry:
                        retry = now + .20
                        adapter = self._acquire(broker, peer, io.session)
                        if adapter is not None:
                            adapter.begin_tx()
                            burst_until = now + settings.maximum_seconds
                    if adapter:
                        adapter.check_active()
                        if frame is not None and frame.is_fresh(self.clock(), MAX_AGE):
                            adapter.write(frame)
                        self._state("forwarding")
                    elif not gate.open:
                        self._state("monitoring")
                elif adapter is None and now >= retry:
                    retry = now + .20
                    adapter = self._acquire(broker, peer, io.session)
                    if adapter is not None:
                        self._start_worker(endpoint, io)
                        self._state("monitoring")
                elif adapter:
                    call, received = self._receive(adapter, io, call)
                    if received:
                        last_rx = now
                    self._state("receiving" if now - last_rx < MAX_AGE else "monitoring")
                await asyncio.sleep(.005)
            self._state("stopped")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._close_io(io)
            if adapter:
                adapter.stop()

    async def _relay(self, adapter, io, seconds):
        deadline = self.clock() + seconds
        tx_started = False
        call = None
        try:
            while not io.stop.is_set() and self.clock() < deadline:
                self._check_worker()
                if io.direction == "send":
                    adapter.check_active()
                    frame = io.frames.take()
                    if frame is not None:
                        if not tx_started:
                            adapter.begin_tx()
                            tx_started = True
                        adapter.write(frame)
                else:
                    call, _ = self._receive(adapter, io, call)
                await asyncio.sleep(.005)
            self._state("stopped")
        except Exception as exc:
            self._fail(exc)
        finally:
            self._close_io(io)
            adapter.stop()

    async def stop(self):
        if self._io:
            self._io.stop.set()
        if self._task:
            await self._task
        if self._worker and self._worker.is_alive():
            await asyncio.to_thread(self._worker.join, .5)
            if self._worker.is_alive():
                self._fail(RuntimeError("Audio driver is still closing"))
