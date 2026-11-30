"""Receive-only adapter boundary. PCM delivery is a separate future interface."""
from typing import Protocol
from .events import ReceiveEvent

class ReceiveAdapter(Protocol):
    def read_event(self, action: str) -> ReceiveEvent:
        ...
