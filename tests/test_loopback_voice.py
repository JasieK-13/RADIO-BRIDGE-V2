import socket
import struct
import pytest
from radio_bridge.audio.loopback_voice import packet, unpack, receive_exact, tone, BLOCK, HEADER

def test_frame_roundtrip():
    p=packet(0,tone(0),clock=lambda:10)
    f,stale=unpack(p,-1,clock=lambda:10.02)
    assert f.sequence==0 and len(f.data)==BLOCK and not stale

def test_stale_frame():
    f,stale=unpack(packet(0,tone(0),clock=lambda:10),-1,clock=lambda:10.2)
    assert stale

def test_bad_sequence_and_timestamp():
    with pytest.raises(ValueError):
        unpack(packet(1,tone(1),clock=lambda:10),-1,clock=lambda:10)
    with pytest.raises(ValueError):
        unpack(packet(0,tone(0),clock=lambda:20),-1,clock=lambda:10)
    with pytest.raises(ValueError):
        unpack(HEADER.pack(0,float("nan"))+bytes(BLOCK),-1,clock=lambda:10)

def test_socket_transfer():
    a,b=socket.socketpair()
    with a,b:
        p=packet(0,tone(0))
        a.sendall(p)
        assert receive_exact(b,len(p))==p
        a.shutdown(socket.SHUT_WR)
        assert receive_exact(b,1) is None

def test_truncated_frame():
    a,b=socket.socketpair()
    with a,b:
        a.sendall(b"x")
        a.shutdown(socket.SHUT_WR)
        with pytest.raises(ValueError):
            receive_exact(b,2)

def test_visible_code_retries(monkeypatch):
    from radio_bridge.audio.loopback_voice import prompt_code
    entries=iter(["", "bad", "  " + "AB"*16 + "  "])
    monkeypatch.setattr("builtins.input",lambda _:next(entries))
    assert prompt_code()=="ab"*16

def test_code_rejects_three_invalid_entries(monkeypatch):
    from radio_bridge.audio.loopback_voice import prompt_code
    monkeypatch.setattr("builtins.input",lambda _:"")
    with pytest.raises(ValueError,match="Three invalid"):
        prompt_code()
