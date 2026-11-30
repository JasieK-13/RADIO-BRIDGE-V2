import pytest
from radio_bridge.audio.overlay_voice import check_addresses, clock_bounds, decode_remote
from radio_bridge.audio.loopback_voice import packet, tone

STATUS={"BackendState":"Running","Self":{"TailscaleIPs":["100.64.1.1"]},
        "Peer":{"peer":{"TailscaleIPs":["100.64.1.2"]}}}

def test_overlay_addresses():
    assert check_addresses("100.64.1.1","100.64.1.2",STATUS)==("100.64.1.1","100.64.1.2")

@pytest.mark.parametrize("local,peer",[("127.0.0.1","100.64.1.2"),("100.64.1.1","8.8.8.8"),
    ("100.64.1.9","100.64.1.2"),("100.64.1.1","100.64.1.9")])
def test_wrong_addresses(local,peer):
    with pytest.raises(ValueError):
        check_addresses(local,peer,STATUS)

def test_remote_clock_offset():
    bounds=clock_bounds(1000,20,1000.05)
    assert decode_remote(packet(0,tone(0),clock=lambda:20.1),-1,bounds,1000.2)[2] is False
    assert decode_remote(packet(0,tone(0),clock=lambda:20.1),-1,bounds,1000.5)[2] is True

def test_slow_clock():
    with pytest.raises(ValueError):
        clock_bounds(1000,20,1000.5)

def test_invalid_sequence():
    with pytest.raises(ValueError):
        decode_remote(packet(3,tone(3),clock=lambda:20.1),-1,(980,980.05),1000.2)
