"""Synthetic event source; never opens a radio, subprocess or network socket."""
from datetime import datetime, timezone
from .events import Kind, ReceiveEvent

ACTIONS = {
    "simulate_rx": Kind.CALL_START,
    "end_rx": Kind.CALL_END,
    "simulate_sms": Kind.SMS,
    "simulate_gps": Kind.GPS,
    "simulate_fault": Kind.FAULT,
    "reset_rx": Kind.RESET,
}

class MockAdapter:
    def read_event(self, action):
        if action not in ACTIONS:
            raise ValueError("Unknown simulation action")
        kind = ACTIONS[action]
        fields = {}
        if kind in (Kind.CALL_START, Kind.CALL_END):
            fields = {"call_id": "TEST-CALL", "radio_id": "TEST-100"}
        elif kind == Kind.SMS:
            fields = {"radio_id": "TEST-100", "text": "!weather"}
        elif kind == Kind.GPS:
            fields = {"radio_id": "TEST-100", "latitude": 0.123456, "longitude": 0.654321}
        return ReceiveEvent(kind=kind, source="mock", timestamp=datetime.now(timezone.utc), **fields)
