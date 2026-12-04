from collections import deque

import pytest

from radio_bridge.audio.endpoints import SimulatedSink, ToneSource
from radio_bridge.audio.pcm import Frame
from radio_bridge.audio.pipeline import AudioPipeline
from radio_bridge.audio.voice_adapter import NativeVoiceAdapter, ReceivedBlock


class MockStationBroker:
    """In-memory peer of a second station with independent ownership."""

    def __init__(self, name, clock):
        self.name = name
        self.clock = clock
        self.remote = None
        self.owner = None
        self.tx = False
        self.call = 0
        self.sequence = 0
        self.audio = deque(maxlen=4)
        self.browser_open = False

    def acquire(self, peer, destination):
        if self.owner is None and self.remote and peer == self.remote.name and destination is None:
            self.owner = object()
            return self.owner

    def open_browser(self):
        lease = self.acquire(self.remote.name, None)
        self.browser_open = lease is not None
        return lease

    def active(self, lease):
        return lease is self.owner and self.remote is not None

    def begin_tx(self, lease):
        if not self.active(lease) or self.tx or self.remote.tx:
            return False
        self.tx = True
        self.call += 1
        self.sequence = 0
        return True

    def send(self, lease, pcm):
        if not self.active(lease) or not self.tx:
            return False
        remote = self.remote
        if remote.owner and not remote.tx:
            remote.audio.append(ReceivedBlock(f"{self.call:032x}", self.sequence, remote.clock(), pcm))
        self.sequence += 1
        return True

    def end_tx(self, lease):
        assert self.active(lease)
        self.tx = False

    def receive(self, lease):
        assert self.active(lease)
        return self.audio.popleft() if self.audio else None

    def release(self, lease):
        if lease is self.owner:
            self.owner = None
            self.tx = self.browser_open = False
            self.audio.clear()

    def disconnect(self):
        other = self.remote
        self.release(self.owner)
        other.release(other.owner)
        self.remote = other.remote = None


@pytest.fixture
def stations():
    now = [1.0]

    def clock():
        return now[0]

    left = MockStationBroker("left", clock)
    right = MockStationBroker("right", lambda: now[0] + 100)
    left.remote, right.remote = right, left
    return now, left, right


def test_two_stations_exchange_tone_with_both_browsers_closed(stations):
    _, left, right = stations
    left_adapter = NativeVoiceAdapter(left, "right", clock=left.clock)
    right_adapter = NativeVoiceAdapter(right, "left", clock=right.clock)
    right_adapter.start("right-native")
    pipeline = AudioPipeline(left_adapter, clock=left.clock)
    pipeline.start(ToneSource(2))
    left_adapter.begin_tx()
    assert pipeline.capture() and pipeline.play()
    assert right_adapter.poll() == ()
    assert pipeline.capture() and pipeline.play()
    received = right_adapter.poll()
    assert len(received) == 2
    assert all(frame.captured_at == 101.0 for frame in received)
    speaker = SimulatedSink()
    speaker.start(received[0].session)
    for frame in received:
        speaker.write(frame)
    assert any(any(frame.data) for frame in speaker.recent())
    assert not left.browser_open and not right.browser_open
    left_adapter.end_tx()
    pipeline.stop()
    right_adapter.stop()
    assert left.owner is right.owner is None


def test_exclusive_browser_native_and_half_duplex_ownership(stations):
    _, left, right = stations
    browser_lease = left.open_browser()
    adapter = NativeVoiceAdapter(left, "right")
    with pytest.raises(RuntimeError, match="unavailable"):
        adapter.start("native")
    left.release(browser_lease)
    adapter.start("native")
    assert left.open_browser() is None
    competitor = NativeVoiceAdapter(left, "right")
    with pytest.raises(RuntimeError, match="unavailable"):
        competitor.start("competitor")
    left.release(browser_lease)
    with pytest.raises(RuntimeError, match="Explicit"):
        adapter.write(Frame("native", 0, 16000, bytes(640)))
    adapter.begin_tx()
    remote = NativeVoiceAdapter(right, "left")
    remote.start("remote")
    with pytest.raises(RuntimeError, match="busy"):
        remote.begin_tx()
    adapter.end_tx()
    remote.begin_tx()
    adapter.stop()
    remote.stop()


def test_disconnect_drops_partial_audio_and_requires_explicit_start(stations):
    _, left, right = stations
    adapter = NativeVoiceAdapter(left, "right", clock=left.clock)
    remote = NativeVoiceAdapter(right, "left", clock=right.clock)
    adapter.start("old")
    remote.start("remote")
    adapter.begin_tx()
    adapter.write(Frame("old", 0, 16000, bytes(640), left.clock()))
    left.disconnect()
    with pytest.raises(ConnectionError):
        adapter.write(Frame("old", 1, 16000, bytes(640), left.clock()))
    with pytest.raises(ConnectionError):
        remote.poll()
    left.remote, right.remote = right, left
    with pytest.raises(RuntimeError, match="closed"):
        adapter.begin_tx()
    adapter.start("new")
    remote.start("remote-new")
    adapter.begin_tx()
    adapter.write(Frame("new", 0, 16000, bytes(640), left.clock()))
    assert remote.poll() == ()
    assert left.sequence == 0
    adapter.stop()
    remote.stop()


def test_stale_blocks_are_rejected_at_both_adapter_boundaries(stations):
    now, left, right = stations
    adapter = NativeVoiceAdapter(left, "right", clock=left.clock)
    remote = NativeVoiceAdapter(right, "left", clock=right.clock)
    adapter.start("tx")
    remote.start("rx")
    adapter.begin_tx()
    adapter.write(Frame("tx", 0, 16000, bytes(640), 0.5))
    adapter.write(Frame("tx", 1, 16000, bytes(640), 1.0))
    assert remote.poll() == ()
    adapter.write(Frame("tx", 2, 16000, bytes(640), 1.0))
    assert left.sequence == 1
    now[0] = 1.3
    assert remote.poll() == ()
    assert not right.audio
    adapter.stop()
    remote.stop()
