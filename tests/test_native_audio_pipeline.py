from dataclasses import replace
import struct
import wave

import pytest

from radio_bridge.audio.endpoints import SimulatedSink, ToneSource, WavSource
from radio_bridge.audio.pipeline import AudioPipeline
from radio_bridge.audio.voice_blocks import VoiceBlockAssembler, split_voice_block


def test_capture_overflow_stale_diagnostics_and_restart():
    now = [1.0]
    sink = SimulatedSink(capacity=1)
    pipeline = AudioPipeline(sink, capacity=2, clock=lambda: now[0])
    first = pipeline.start(ToneSource(4))
    for _ in range(3):
        assert pipeline.capture()
    assert pipeline.diagnostics()["queued"] == 2
    assert pipeline.diagnostics()["overflow"] == 1
    assert pipeline.play()
    assert sink.recent()[0].sequence == 1
    assert 4000 < pipeline.diagnostics()["peak"] <= 4096
    assert -22 < pipeline.diagnostics()["rms_dbfs"] < -20
    now[0] = 1.2
    assert not pipeline.play()
    assert pipeline.diagnostics()["stale"] == 1
    assert pipeline.capture()
    assert pipeline.play()
    assert len(sink.recent()) == 1
    assert not pipeline.capture()
    assert pipeline.diagnostics()["exhausted"]
    pipeline.stop()
    pipeline.stop()
    assert not pipeline.play() and not sink.recent()
    assert pipeline.diagnostics()["overflow"] == 1
    second = pipeline.start(ToneSource(1))
    assert first != second
    assert pipeline.capture() and pipeline.play()
    assert sink.recent()[0].session == second
    pipeline.reset()
    assert not sink.recent()
    assert pipeline.diagnostics()["played"] == 0


def test_wav_through_existing_block_format_to_simulated_speakers(tmp_path):
    fixture = tmp_path / "analogue.wav"
    pcm = struct.pack("<h", 1600) * 960
    with wave.open(str(fixture), "wb") as writer:
        writer.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        writer.writeframes(pcm)

    speaker = SimulatedSink()

    class LoopbackSink:
        def start(self, session):
            self.packer = VoiceBlockAssembler(session)
            self.seq = 0
            speaker.start("remote")

        def write(self, frame):
            block = self.packer.offer(frame, now=3.0)
            if block is not None:
                for received in split_voice_block(block, "remote", self.seq, 12.0):
                    speaker.write(received)
                self.seq += 1

        def stop(self):
            speaker.stop()

    pipeline = AudioPipeline(LoopbackSink(), clock=lambda: 3.0)
    pipeline.start(WavSource(fixture))
    while pipeline.capture():
        assert pipeline.play()
    delivered = speaker.recent()
    assert [f.sequence for f in delivered] == [0, 1]
    assert b"".join(f.data for f in delivered) == pcm[:1280]
    assert all(f.captured_at == 12 for f in delivered)
    assert pipeline.diagnostics()["played"] == 3
    pipeline.stop()
    assert not speaker.recent()


def test_wav_pads_final_frame_and_rejects_truncated_data(tmp_path):
    fixture = tmp_path / "short.wav"
    with wave.open(str(fixture), "wb") as writer:
        writer.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        writer.writeframes(b"\x01\x00" * 20)
    frames = list(WavSource(fixture).open("test", lambda: 0.0))
    assert len(frames) == 1
    assert frames[0].data == b"\x01\x00" * 20 + bytes(600)
    fixture.write_bytes(fixture.read_bytes()[:-2])
    with pytest.raises(ValueError, match="Truncated"):
        list(WavSource(fixture).open("test", lambda: 0.0))


def test_sink_fault_clears_buffer_and_closes_source():
    source_closed = []

    class Source(ToneSource):
        def open(self, session, clock):
            try:
                yield from super().open(session, clock)
            finally:
                source_closed.append(session)

    class BrokenSink(SimulatedSink):
        def write(self, frame):
            raise OSError("simulated output failure")

    pipeline = AudioPipeline(BrokenSink())
    session = pipeline.start(Source(3))
    assert pipeline.capture() and pipeline.capture()
    with pytest.raises(OSError):
        pipeline.play()
    assert source_closed == [session]
    assert pipeline.diagnostics()["state"] == "fault"
    assert pipeline.diagnostics()["queued"] == 0
    assert pipeline.diagnostics()["error"] == "OSError"
    assert not pipeline.capture()
    with pytest.raises(RuntimeError):
        pipeline.start(Source(1))
    pipeline.reset()
    assert pipeline.start(Source(1)) != session
    pipeline.stop()


def test_wrong_session_fault_and_partial_start_cleanup():
    class WrongSession(ToneSource):
        def open(self, session, clock):
            for frame in super().open(session, clock):
                yield replace(frame, session="old")

    sink = SimulatedSink()
    pipeline = AudioPipeline(sink)
    pipeline.start(WrongSession(1))
    with pytest.raises(ValueError, match="current source session"):
        pipeline.capture()
    assert pipeline.diagnostics()["state"] == "fault"
    assert not sink.recent()

    stopped = []

    class BrokenStart(SimulatedSink):
        def start(self, session):
            raise OSError("simulated setup failure")

        def stop(self):
            stopped.append(True)

    pipeline = AudioPipeline(BrokenStart())
    with pytest.raises(OSError):
        pipeline.start(ToneSource(1))
    assert stopped == [True]
    assert pipeline.diagnostics()["state"] == "fault"



def test_future_timestamp_cannot_age_into_valid_audio():
    now = [1.0]

    class FutureFrame(ToneSource):
        def open(self, session, clock):
            for frame in super().open(session, clock):
                yield replace(frame, captured_at=1.1)

    pipeline = AudioPipeline(SimulatedSink(), clock=lambda: now[0])
    pipeline.start(FutureFrame(1))
    assert pipeline.capture()
    now[0] = 1.12
    assert not pipeline.play()
    assert pipeline.diagnostics()["stale"] == 1
    pipeline.stop()


def test_foreign_thread_cannot_change_pipeline_state():
    from concurrent.futures import ThreadPoolExecutor

    pipeline = AudioPipeline(SimulatedSink())
    pipeline.start(ToneSource(1))
    with ThreadPoolExecutor(max_workers=1) as executor:
        with pytest.raises(RuntimeError, match="owner thread"):
            executor.submit(pipeline.stop).result(timeout=2)
    assert pipeline.capture()
    pipeline.stop()


def test_interrupted_playout_cleans_up_before_reraising():
    class InterruptedSink(SimulatedSink):
        def write(self, frame):
            super().write(frame)
            raise KeyboardInterrupt

    sink = InterruptedSink()
    pipeline = AudioPipeline(sink)
    pipeline.start(ToneSource(1))
    assert pipeline.capture()
    with pytest.raises(KeyboardInterrupt):
        pipeline.play()
    assert not sink.recent()
    assert pipeline.diagnostics()["error"] == "KeyboardInterrupt"
