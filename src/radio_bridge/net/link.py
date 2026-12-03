"""One authenticated peer link: handshake, heartbeat, dedup and bounds.

A Link exists only after a successful mutual handshake. It owns one
reader/writer pair and the per-direction sequence spaces; the manager owns
configuration, dialing, dedup between links and status reporting.
"""
import asyncio
import collections
import logging
import time

from .protocol import (
    MAX_MESSAGES_PER_WINDOW,
    RATE_WINDOW_SECONDS,
    ProtocolError,
    decode_frames,
    encode,
    validate,
)

from .voice import CAP, MAX_AGE

log = logging.getLogger("radio_bridge.net")

HANDSHAKE_TIMEOUT = 10.0
HEARTBEAT_INTERVAL = 5.0
# Documented rule (plan §9): OFFLINE after 3 missed 5 s heartbeats.
OFFLINE_AFTER = HEARTBEAT_INTERVAL * 3
BACKOFF_BASE = 2.0
BACKOFF_CAP = 60.0
MAX_OUTBOUND_QUEUE = 64


def monotonic_ms():
    return int(time.monotonic() * 1000)


class LinkClosed(Exception):
    """Protocol-level termination with a machine-readable code."""

    def __init__(self, code, reason):
        super().__init__(reason)
        self.code = code
        self.reason = reason


class Link:
    def __init__(self, manager, peer_id, reader, writer, inbound, remote_addr,
                 remote_fingerprint, remote_id, remote_name, remote_version, remote_caps):
        self.manager = manager
        self.peer_id = peer_id
        self.reader = reader
        self.writer = writer
        self.inbound = inbound
        self.remote_addr = remote_addr
        self.remote_fingerprint = remote_fingerprint
        self.remote_id = remote_id
        self.remote_name = remote_name
        self.remote_version = remote_version
        self.remote_caps = remote_caps
        self.session = None
        self.sent_seq = 0
        self.last_rx_seq = -1
        self.last_rx = time.monotonic()
        self.latency_ms = None
        self._outstanding_ping = None  # (seq, t_ms)
        self._last_ping_sent = self.last_rx  # fixed cadence, see maybe_ping
        self.pending_buffer = b""      # bytes read beyond the handshake frame
        self._queue = asyncio.Queue(MAX_OUTBOUND_QUEUE)
        self._recv_times = collections.deque()
        self._voice_times = collections.deque()
        self._voice_queue = collections.deque(maxlen=4)
        self._wake = asyncio.Event()
        self._last_voice_seq = -1
        self.closed = False
        self.close_code = None
        self.close_reason = None

    # -- outbound -----------------------------------------------------------

    def send(self, message):
        """Queue a message; returns False once closed. Drops oldest on overflow."""
        if message.get("type") == "VOICE":
            return self.send_voice(message)
        if self.closed:
            return False
        message["seq"] = self.sent_seq
        self.sent_seq += 1
        try:
            self._queue.put_nowait(encode(message))
        except asyncio.QueueFull:
            try:
                self._queue.get_nowait()  # bounded queue: drop oldest
            except asyncio.QueueEmpty:
                pass
            self._queue.put_nowait(encode(message))
        self._wake.set()
        return True

    def send_voice(self, message):
        if self.closed or CAP not in self.remote_caps:
            return False
        message = dict(message)
        message["seq"] = self.sent_seq
        if message.get("type") != "VOICE" or message.get("session") != self.session or validate(message):
            return False
        self.sent_seq += 1
        if message["kind"] == "end":
            self._voice_queue = collections.deque((item for item in self._voice_queue if item[1].get("call") != message["call"]), maxlen=4)
        self._voice_queue.append((time.monotonic(), message))
        self._wake.set()
        return True

    async def write_now(self, message):
        """Direct write used during the handshake (before the pump starts)."""
        message["seq"] = self.sent_seq
        self.sent_seq += 1
        self.writer.write(encode(message))
        await self.writer.drain()

    async def _pump(self):
        while not self.closed:
            if not self._queue.empty():
                frame = self._queue.get_nowait()
            elif self._voice_queue:
                stamp, message = self._voice_queue.popleft()
                if time.monotonic()-stamp > MAX_AGE:
                    continue
                frame = encode(message)
            else:
                self._wake.clear()
                await self._wake.wait()
                continue
            if self.closed:
                break
            self.writer.write(frame)
            try:
                await asyncio.wait_for(self.writer.drain(), timeout=1.0)
            except (OSError, asyncio.TimeoutError):
                self._fail("write_timeout", "peer write stalled")
                return

    # -- inbound ------------------------------------------------------------

    def _rate_ok(self, now):
        window = now - RATE_WINDOW_SECONDS
        while self._recv_times and self._recv_times[0] < window:
            self._recv_times.popleft()
        self._recv_times.append(now)
        return len(self._recv_times) <= MAX_MESSAGES_PER_WINDOW

    def _note_rx(self):
        self.last_rx = time.monotonic()

    async def _handle(self, message):
        if isinstance(message, dict) and message.get("type") == "VOICE":
            if CAP not in self.remote_caps or validate(message) or message.get("session") != self.session:
                return
            now = time.monotonic()
            while self._voice_times and self._voice_times[0] < now-1:
                self._voice_times.popleft()
            if len(self._voice_times) >= 35:
                return
            self._voice_times.append(now)
            if message["seq"] <= self._last_voice_seq:
                return
            self._last_voice_seq = message["seq"]
            self.manager.voice.incoming(self, message)
            return
        if not self._rate_ok(time.monotonic()):
            self._fail("rate_limit", "inbound rate limit exceeded")
            raise LinkClosed("rate_limit", "inbound rate limit exceeded")
        problem = validate(message)
        if problem:
            self._fail("protocol_error", problem)
            raise LinkClosed("protocol_error", problem)
        if message["session"] != self.session:
            self._fail("protocol_error", "session mismatch")
            raise LinkClosed("protocol_error", "session mismatch")
        if message["type"] == "PING":
            if message["seq"] <= self.last_rx_seq:
                return  # duplicate / out-of-order: drop silently
            self.last_rx_seq = message["seq"]
            self._note_rx()
            self.send({"type": "PONG", "session": self.session,
                       "t_ms": message["t_ms"], "ping_seq": message["seq"]})
        elif message["type"] == "PONG":
            if message["seq"] <= self.last_rx_seq:
                return
            self.last_rx_seq = message["seq"]
            self._note_rx()
            if self._outstanding_ping and self._outstanding_ping[0] == message["ping_seq"]:
                self.latency_ms = monotonic_ms() - message["t_ms"]
                self._outstanding_ping = None
        elif message["type"] == "MSG":
            if message["seq"] <= self.last_rx_seq:
                return
            self.last_rx_seq = message["seq"]
            self._note_rx()
            # Temporary test messaging (CR-20261130-peer-text-smoke).
            try:
                self.manager.on_peer_message(self, message)
            except Exception:  # pragma: no cover - must never kill the link
                log.exception("Peer message handler failed")
        elif message["type"] == "UDP_INFO":
            if message["seq"] <= self.last_rx_seq:
                return
            self.last_rx_seq = message["seq"]
            self._note_rx()
            try:
                self.manager.on_udp_info(self, message)
            except Exception:  # pragma: no cover - never kill the link
                log.exception("UDP info handler failed")
        elif message["type"] == "STATIONS":
            if message["seq"] <= self.last_rx_seq:
                return
            self.last_rx_seq = message["seq"]
            self._note_rx()
            try:
                self.manager.on_stations(self, message["stations"])
            except Exception:  # pragma: no cover - must never kill the link
                log.exception("Station list handler failed")
        elif message["type"] == "LOCATION":
            if message["seq"] <= self.last_rx_seq:
                return
            self.last_rx_seq = message["seq"]
            self._note_rx()
            try:
                self.manager.on_location(self, message)
            except Exception:  # pragma: no cover - must never kill the link
                log.exception("Location handler failed")
        elif message["type"] == "ERROR":
            self._note_rx()
            self._fail("error", "%s: %s" % (message["code"], message["reason"]))
            raise LinkClosed(message["code"], message["reason"])
        else:
            # HELLO/CHALLENGE/AUTH/HELLO_ACK are handshake-only; receiving one
            # on an established link is a protocol violation.
            self._fail("protocol_error", "unexpected handshake message")
            raise LinkClosed("protocol_error", "unexpected handshake message")

    async def run(self):
        """Receive loop. Returns when the link closes for any reason."""
        pump = asyncio.create_task(self._pump())
        buffer = self.pending_buffer
        self.pending_buffer = b""
        try:
            while not self.closed:
                chunk = await self.reader.read(65536)
                if not chunk:
                    self._fail("eof", "connection closed by peer")
                    return
                buffer += chunk
                try:
                    messages, buffer = decode_frames(buffer)
                except ProtocolError as exc:
                    self._fail("protocol_error", str(exc))
                    return
                for message in messages:
                    if self.closed:
                        return
                    try:
                        await self._handle(message)
                    except LinkClosed:
                        return
        finally:
            pump.cancel()
            if not self.closed:
                self._fail("closed", "link stopped")
            self.manager.on_link_closed(self)

    # -- heartbeat ----------------------------------------------------------

    def maybe_ping(self, now):
        """Heartbeat on a fixed cadence, independent of inbound traffic, so
        both directions measure latency. Three missed intervals = OFFLINE."""
        if self.closed:
            return
        if now - self._last_ping_sent < HEARTBEAT_INTERVAL:
            return
        seq = self.sent_seq
        self._outstanding_ping = (seq, monotonic_ms())
        self._last_ping_sent = now
        self.send({"type": "PING", "session": self.session, "t_ms": self._outstanding_ping[1]})

    def is_stale(self, now):
        return not self.closed and now - self.last_rx >= OFFLINE_AFTER

    # -- lifecycle ----------------------------------------------------------

    def _fail(self, code, reason):
        if self.closed:
            return
        self.closed = True
        self.close_code = code
        self.close_reason = reason
        try:
            self.writer.close()
        except Exception:  # pragma: no cover - transport teardown noise
            pass

    def close(self, code, reason):
        self._fail(code, reason)
