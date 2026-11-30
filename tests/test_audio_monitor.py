import struct
import pytest
from radio_bridge.audio.monitor import MonitorQueue, speaker_block, SAMPLES

A = struct.pack("<h", 800) * SAMPLES
B = struct.pack("<h", -400) * SAMPLES

def test_queue_fifo():
    q = MonitorQueue(clock=lambda: 0)
    q.push(A)
    q.push(B)
    assert q.pop() == A
    assert q.pop() == B
    assert q.status()["played"] == 2

def test_overflow_drops_oldest():
    q = MonitorQueue(capacity=1, clock=lambda: 0)
    q.push(A)
    q.push(B)
    assert q.pop() == B
    assert q.status()["overflow"] == 1

def test_stale_becomes_silence():
    clock = [0]
    q = MonitorQueue(clock=lambda: clock[0])
    q.push(A)
    clock[0] = 0.2
    assert q.pop() == bytes(SAMPLES * 2)
    assert q.status()["stale"] == 1
    assert q.status()["silence"] == 1

def test_clear_discards_pending():
    q = MonitorQueue(clock=lambda: 0)
    q.push(A)
    q.clear()
    assert q.status()["queued"] == 0
    assert q.pop() == bytes(SAMPLES * 2)

def test_speaker_block():
    assert speaker_block(A, 2) == struct.pack("<hh", 200, 200) * SAMPLES
    assert speaker_block(B, 1) == struct.pack("<h", -100) * SAMPLES

def test_queue_limits():
    with pytest.raises(ValueError):
        MonitorQueue(capacity=11)
    with pytest.raises(ValueError):
        MonitorQueue(max_age=1)

def test_invalid_block():
    with pytest.raises(ValueError):
        MonitorQueue().push(b"bad")
    with pytest.raises(ValueError):
        speaker_block(A, 3)
