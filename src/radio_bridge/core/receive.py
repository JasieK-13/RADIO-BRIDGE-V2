"""Translate normalized events into UI state and synthetic storage records."""
from dataclasses import dataclass
from ..decoders.events import Kind, ReceiveEvent

@dataclass(frozen=True)
class Result:
    receiver: str
    log_kind: str
    log_text: str
    record_category: str | None = None
    record: dict | None = None

def reduce_receive(state: str, event: ReceiveEvent) -> Result:
    if not event.synthetic or event.source != "mock":
        raise ValueError("Only mock events accepted in this release")
    kind = event.kind
    if kind == Kind.CALL_START:
        if state != "Idle":
            raise ValueError("Receiver must be idle before starting RX")
        return Result("Receiving (demo)", "RX", "Synthetic DMR voice call started")
    if kind == Kind.CALL_END:
        if state != "Receiving (demo)":
            raise ValueError("No simulated call active.")
        return Result("Idle", "RX", "Synthetic call ended")
    if kind == Kind.RESET:
        return Result("Idle", "SYSTEM", "Mock receiver reset")
    if kind == Kind.FAULT:
        return Result("Fault (demo)", "FAULT", "Synthetic decoder failure; RF remains disabled")
    if state == "Fault (demo)":
        raise ValueError("Reset simulated receiver before processing data.")
    if kind == Kind.SMS:
        return Result(state, "SMS", "Synthetic command received", "messages",
                      {"from": event.radio_id, "text": event.text, "time": event.utc, "synthetic": True})
    if kind == Kind.GPS:
        return Result(state, "GPS", "Synthetic location report received", "positions",
                      {"radio": event.radio_id, "latitude": event.latitude, "longitude": event.longitude,
                       "time": event.utc, "synthetic": True})
    raise ValueError("Unsupported receive event")
