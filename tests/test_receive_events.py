from datetime import datetime, timezone
from dataclasses import replace
import pytest
from radio_bridge.decoders.events import Kind, ReceiveEvent
from radio_bridge.decoders.mock import MockAdapter
from radio_bridge.core.receive import reduce_receive
from radio_bridge.core.state import Gateway, InvalidAction

def test_adapter_events():
    adapter = MockAdapter()
    for action, kind in [("simulate_rx", Kind.CALL_START), ("end_rx", Kind.CALL_END),
                         ("simulate_sms", Kind.SMS), ("simulate_gps", Kind.GPS),
                         ("simulate_fault", Kind.FAULT), ("reset_rx", Kind.RESET)]:
        event = adapter.read_event(action)
        assert event.kind == kind and event.synthetic
        assert event.timestamp.utcoffset() is not None
    with pytest.raises(ValueError):
        adapter.read_event("enable_tx")

@pytest.mark.parametrize("coords", [(91, 0), (0, 181), (float("nan"), 0), (True, 0)])
def test_bad_positions(coords):
    with pytest.raises(ValueError):
        ReceiveEvent(Kind.GPS, "mock", datetime.now(timezone.utc),
                     radio_id="TEST", latitude=coords[0], longitude=coords[1])

def test_reject_live_events():
    event = MockAdapter().read_event("simulate_rx")
    with pytest.raises(ValueError):
        reduce_receive("Idle", replace(event, synthetic=False))

def test_gateway_receive_pipeline(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.dispatch("simulate_rx", {})
    with pytest.raises(InvalidAction):
        gateway.dispatch("simulate_rx", {})
    gateway.dispatch("end_rx", {})
    gateway.dispatch("simulate_sms", {})
    gateway.dispatch("simulate_gps", {})
    state = gateway.snapshot()
    assert state["messages"][0]["synthetic"]
    assert state["positions"][0]["synthetic"]
    gateway.dispatch("simulate_fault", {})
    with pytest.raises(InvalidAction):
        gateway.dispatch("simulate_gps", {})
    assert not gateway.snapshot()["transmitter"]["enabled"]
    gateway.dispatch("reset_rx", {})
    assert gateway.snapshot()["receiver"]["state"] == "Idle"
