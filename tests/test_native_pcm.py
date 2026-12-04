import base64
import math

import pytest

from radio_bridge.audio.pcm import Frame, FrameBuffer
from radio_bridge.audio.voice_blocks import VoiceBlockAssembler, split_voice_block
from radio_bridge.net.voice import BLOCK, valid_voice


def frame(sequence=0, *, session="call", at=1.0):
    return Frame(session, sequence, 16000, bytes([sequence % 256]) * 640, at)


@pytest.mark.parametrize("changes", [
    {"session": ""}, {"sequence": True}, {"sequence": -1}, {"rate": 44100},
    {"data": bytes(638)}, {"data": bytearray(640)}, {"captured_at": math.nan},
    {"captured_at": -1.0},
])
def test_frame_rejects_invalid_fields(changes):
    fields = dict(session="call", sequence=0, rate=16000, data=bytes(640), captured_at=1.0)
    with pytest.raises(ValueError):
        Frame(**(fields | changes))


def test_queue_bounds_and_order():
    buffer = FrameBuffer(capacity=2)
    for sequence in range(3):
        assert buffer.push(frame(sequence))
    assert not buffer.push(frame(1))
    with pytest.raises(ValueError):
        buffer.push(frame(3, session="new"))
    assert buffer.status() == {"queued": 2, "dropped": 1}
    assert [buffer.pop().sequence, buffer.pop().sequence] == [1, 2]
    assert buffer.pop() is None
    buffer.reset()
    assert buffer.push(frame(session="new"))


def test_block_matches_existing_voice_contract():
    assembler = VoiceBlockAssembler("call")
    assert assembler.offer(frame(), now=1.0) is None
    payload = assembler.offer(frame(1), now=1.02)
    assert len(payload) == BLOCK == 1280
    assert valid_voice({"seq": 5, "call": "a" * 32, "kind": "data",
                        "pcm": base64.b64encode(payload).decode()}) is None
    left, right = split_voice_block(payload, "received", 5, 9.0)
    assert (left.sequence, right.sequence) == (10, 11)
    assert left.data + right.data == payload
    assert left.session == right.session == "received"
    assert left.captured_at == right.captured_at == 9.0


def test_block_avoids_replay_gaps_and_mixed_sessions():
    assembler = VoiceBlockAssembler("call")
    assert assembler.offer(frame(), now=1.0) is None
    assert assembler.offer(frame(0), now=1.01) is None
    assert assembler.offer(frame(2), now=1.02) is None
    assert assembler.offer(frame(3, at=1.5), now=1.5) is None
    with pytest.raises(ValueError):
        assembler.offer(frame(4, session="other"), now=1.5)
    assert assembler.offer(frame(4, at=1.51), now=1.51) == frame(3).data + frame(4).data
    assert assembler.offer(frame(5, at=2.0), now=1.9) is None
    assert assembler.offer(frame(6, at=0.0), now=1.9) is None
    assert assembler.offer(frame(7, at=1.9), now=1.9) is None
    with pytest.raises(ValueError):
        assembler.offer(Frame("call", 8, 48000, bytes(1920), 1.9), now=1.9)
    with pytest.raises(ValueError):
        split_voice_block(bytes(1279), "call", 0, 1.0)
    with pytest.raises(ValueError):
        split_voice_block(bytes(1280), "call", True, 1.0)
