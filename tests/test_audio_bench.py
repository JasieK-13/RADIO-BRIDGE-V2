import io
import wave
from radio_bridge.audio.bench import synthetic_wav

def test_synthetic_playback_data():
    data, count = synthetic_wav()
    assert count == 50
    with wave.open(io.BytesIO(data), "rb") as source:
        assert source.getnchannels() == 1
        assert source.getsampwidth() == 2
        assert source.getframerate() == 16000
        assert source.getnframes() == 16000
        pcm = source.readframes(16000)
        assert len(pcm) == 32000
        assert any(pcm)
