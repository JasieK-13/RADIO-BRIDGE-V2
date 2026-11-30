"""Normalized synthetic/authorized receive metadata; no decoder-specific parsing."""
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from math import isfinite

class Kind(str, Enum):
    CALL_START = "call_start"
    CALL_END = "call_end"
    SMS = "sms"
    GPS = "gps"
    FAULT = "fault"
    RESET = "reset"

@dataclass(frozen=True)
class ReceiveEvent:
    kind: Kind
    source: str
    timestamp: datetime
    synthetic: bool = True
    radio_id: str | None = None
    text: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    call_id: str | None = None

    def __post_init__(self):
        if not isinstance(self.kind, Kind):
            raise ValueError("Unknown event kind")
        if not isinstance(self.source, str) or not self.source or len(self.source) > 64:
            raise ValueError("Invalid source")
        if not isinstance(self.timestamp, datetime) or self.timestamp.utcoffset() is None:
            raise ValueError("Timestamp must be timezone-aware")
        if type(self.synthetic) is not bool:
            raise ValueError("Synthetic flag required")
        if self.radio_id is not None and (not isinstance(self.radio_id, str) or not 1 <= len(self.radio_id) <= 64):
            raise ValueError("Invalid radio identifier")
        if self.kind in (Kind.CALL_START, Kind.CALL_END) and (not isinstance(self.call_id, str) or not 1 <= len(self.call_id) <= 64):
            raise ValueError("Call identifier required")
        if self.kind == Kind.SMS and (not self.radio_id or not isinstance(self.text, str) or not 1 <= len(self.text) <= 500):
            raise ValueError("Invalid SMS")
        if self.kind == Kind.GPS:
            if not self.radio_id:
                raise ValueError("GPS radio identifier required")
            for value, limit in ((self.latitude, 90), (self.longitude, 180)):
                if type(value) not in (int, float) or not isfinite(value) or not -limit <= value <= limit:
                    raise ValueError("Invalid position")

    @property
    def utc(self):
        return self.timestamp.astimezone(timezone.utc).isoformat(timespec="milliseconds")
