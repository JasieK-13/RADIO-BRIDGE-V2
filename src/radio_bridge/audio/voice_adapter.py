"""Native-side adapter contract. Production voice ownership is coordinated separately."""
from dataclasses import dataclass
from time import monotonic
from typing import Protocol

from .endpoints import Clock
from .pcm import Frame
from .voice_blocks import MAX_AGE, VoiceBlockAssembler, split_voice_block


@dataclass(frozen=True)
class ReceivedBlock:
    call: str
    sequence: int
    received_at: float
    pcm: bytes


class VoiceBrokerPort(Protocol):
    """Called on one owner thread. Tokens are exclusive and generation-specific."""

    def acquire(self, peer: str, destination: str | None) -> object | None: ...
    def active(self, lease: object) -> bool: ...
    def begin_tx(self, lease: object) -> bool: ...
    def send(self, lease: object, pcm: bytes) -> bool: ...
    def end_tx(self, lease: object) -> None: ...
    def receive(self, lease: object) -> ReceivedBlock | None: ...
    def release(self, lease: object) -> None:
        """Stop TX, clear RX, and release only this token. Stale releases are harmless."""


class NativeVoiceAdapter:
    """Single-threaded bridge for one explicit local audio session.

    It implements AudioSink for capture and exposes a nonblocking receive poll.
    No worker, WebSocket, device, routing decision, or implicit TX is started.
    """

    def __init__(self, broker: VoiceBrokerPort, peer: str, *, destination: str | None = None,
                 clock: Clock = monotonic):
        self._broker = broker
        self._peer = peer
        self._destination = destination
        self._clock = clock
        self._lease = None
        self._session = None
        self._assembler = None
        self._used_tx = False

    def start(self, session: str) -> None:
        if self._lease is not None:
            raise RuntimeError("Native voice session is already open")
        lease = self._broker.acquire(self._peer, self._destination)
        if lease is None:
            raise RuntimeError("Voice owner or route unavailable")
        self._lease = lease
        self._session = session

    def _active_lease(self) -> object:
        lease = self._lease
        if lease is None:
            raise RuntimeError("Native voice session is closed")
        if not self._broker.active(lease):
            self.stop()
            raise ConnectionError("Native voice ownership or route was lost")
        return lease

    def begin_tx(self) -> None:
        lease = self._active_lease()
        if self._used_tx or not self._broker.begin_tx(lease):
            raise RuntimeError("Voice busy or TX already used for this session")
        self._assembler = VoiceBlockAssembler(self._session)
        self._used_tx = True

    def check_active(self) -> None:
        self._active_lease()

    def write(self, frame: Frame) -> None:
        lease = self._active_lease()
        if self._assembler is None:
            raise RuntimeError("Explicit native TX start required")
        pcm = self._assembler.offer(frame, now=self._clock())
        if pcm is not None and not self._broker.send(lease, pcm):
            self.stop()
            raise ConnectionError("Voice broker refused the active TX block")

    def end_tx(self) -> None:
        if self._assembler is not None:
            lease = self._active_lease()
            self._assembler = None
            try:
                self._broker.end_tx(lease)
            except Exception:
                self.stop()
                raise

    def poll(self) -> tuple[Frame, ...]:
        block = self._broker.receive(self._active_lease())
        if block is None or not 0 <= self._clock() - block.received_at < MAX_AGE:
            return ()
        return split_voice_block(block.pcm, block.call, block.sequence, block.received_at)

    def stop(self) -> None:
        lease = self._lease
        self._lease = self._session = self._assembler = None
        self._used_tx = False
        if lease is not None:
            self._broker.release(lease)
