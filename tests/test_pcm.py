import wave
import pytest
from radio_bridge.audio.pcm import Frame, FrameBuffer, read_wav

def frame(seq=0, session="test", rate=8000):
    return Frame(session, seq, rate, bytes(rate // 50 * 2))

@pytest.mark.parametrize("rate", [8000, 16000, 48000])
def test_frame_sizes(rate):
    assert len(frame(rate=rate).data) == rate // 25

@pytest.mark.parametrize("args", [("", 0, 8000, bytes(320)), ("x", -1, 8000, bytes(320)),
    ("x", 0, 44100, bytes(1764)), ("x", 0, 8000, b"short")])
def test_bad_frames(args):
    with pytest.raises(ValueError):
        Frame(*args)

def test_buffer_drop_duplicate_and_reset():
    q = FrameBuffer(2)
    for i in range(3):
        assert q.push(frame(i))
    assert not q.push(frame(2))
    assert q.status() == {"queued": 2, "dropped": 1}
    assert q.pop().sequence == 1
    with pytest.raises(ValueError):
        q.push(frame(3, "other"))
    with pytest.raises(ValueError):
        q.push(frame(3, rate=16000))
    q.reset()
    assert q.pop() is None
    assert q.push(frame(0, "other"))
    assert q.status() == {"queued": 1, "dropped": 0}

def test_wav_stream(tmp_path):
    path = tmp_path / "synthetic.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(b"\x01\x00" * 200)
    frames = list(read_wav(path, "fixture"))
    assert [f.sequence for f in frames] == [0, 1]
    assert frames[0].data == b"\x01\x00" * 160
    assert frames[1].data == b"\x01\x00" * 40 + bytes(240)

def test_reject_stereo_wav(tmp_path):
    path = tmp_path / "stereo.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(8000)
        out.writeframes(bytes(640))
    with pytest.raises(ValueError):
        list(read_wav(path, "fixture"))
