import asyncio
import math
from time import monotonic, sleep

import pytest
from fastapi.testclient import TestClient

from fake_native_devices import FakeDevices
from radio_bridge.audio.device_settings import DeviceCatalog, DeviceSelection, logical_endpoints
from radio_bridge.audio.live_portaudio import LivePortAudio
from radio_bridge.audio.native_gateway import AudioStats, Mailbox, NativeGateway
from radio_bridge.audio.pcm import Frame
from radio_bridge.audio.resample import StreamingResampler, encode_le, samples_le
from radio_bridge.audio.sounddevice_io import AudioDeviceError
from radio_bridge.audio.squelch import GateSettings, Squelch
from radio_bridge.web.server import create_app


def tone(rate, frequency, sequence, session="tone"):
    count = rate // 50
    return Frame(session, sequence, rate, encode_le(
        round(12000 * math.sin(2 * math.pi * frequency * (sequence * count + i) / rate))
        for i in range(count)), 1.0)


def rms(frame):
    samples = samples_le(frame.data)
    return math.sqrt(sum(value**2 for value in samples) / len(samples))


@pytest.mark.parametrize("system,preferred,fallback", [
    ("win32", "Windows WASAPI", "MME"),
    ("linux", "PulseAudio", "ALSA"),
])
def test_logical_audio_selection_recommends_native_backend_and_respects_saved(system, preferred, fallback):
    def format(backend, rate, channels, identifier=None):
        return dict(backend=backend, name="Test interface", rate=rate, channels=channels,
                    identifier=identifier, default_rate=48000)

    saved = format(fallback, 16000, 1)
    native = format(preferred, 48000, 2)
    formats = [saved, native, format(preferred, 48000, 1), format(preferred, 16000, 2)]
    assert logical_endpoints(formats, system=system)[0]["recommended"] == native
    assert logical_endpoints(formats, saved, system=system)[0]["recommended"] == saved
    formats.extend([format(preferred, 48000, 2, "left"), format(preferred, 48000, 2, "right")])
    assert len(logical_endpoints(formats, system=system)) == 3


def test_squelch_rejects_stale_order_uses_hysteresis_and_requires_quiet_after_maximum():
    gate = Squelch(GateSettings(activation_ms=40, hang_ms=80))

    def feed(ms, gain):
        return gate.feed(Frame("s", ms, 16000, encode_le([gain] * 320), ms / 1000))

    assert not feed(100, 100)
    assert not feed(120, 10000)
    assert not feed(140, 10000)
    assert not feed(130, 10000)
    assert feed(180, 10000)
    assert feed(220, 200)  # Above close (-46 dBFS); below the open threshold.
    assert not gate.expire(.280)
    assert gate.expire(.301)
    gate.require_quiet()
    for ms in range(320, 500, 20):
        assert not feed(ms, 10000)
    for ms in range(500, 620, 20):
        assert not feed(ms, 0)
    assert not feed(620, 10000)
    assert feed(680, 10000)
    with pytest.raises(ValueError):
        GateSettings.parse({"maximum_seconds": 60})


def test_streaming_filter_preserves_passband_and_rejects_aliases():
    speech = StreamingResampler(48000, 16000)
    aliased = StreamingResampler(48000, 16000)
    for sequence in range(3):
        frame = speech.convert(tone(48000, 1000, sequence))
        stopband = aliased.convert(tone(48000, 11000, sequence))
    assert len(frame.data) == 640 and frame.captured_at == 1.0
    assert 8200 < rms(frame) < 8750
    assert rms(stopband) < rms(frame) / 100
    restore = StreamingResampler(16000, 48000)
    restore.convert(tone(16000, 1000, 1))
    restored = restore.convert(frame)
    assert len(restored.data) == 1920 and 8000 < rms(restored) < 9000
    silence = Frame("new", 0, 48000, bytes(1920), 1.0)
    assert speech.convert(silence).data == bytes(640)


@pytest.mark.parametrize("host,rate,channels", [("Windows WASAPI", 48000, 2), ("ALSA", 16000, 1)])
def test_device_identity_handles_reordering_and_fails_closed(host, rate, channels):
    backend = FakeDevices(host, rate, channels)
    catalog = DeviceCatalog(backend)
    rows = catalog.discover("input")
    assert [row["rate"] for row in rows] == [rate] * channels
    selection = DeviceSelection.parse(rows[-1])
    assert catalog.resolve(selection, "input").device == 0
    backend.inventory.reverse()
    assert catalog.resolve(selection, "input").device == 1
    backend.inventory[1]["name"] = "Renamed"
    with pytest.raises(AudioDeviceError, match="missing"):
        catalog.resolve(selection, "input")
    backend.inventory[1]["name"] = selection.name
    backend.rate = 16000 if rate == 48000 else 48000
    with pytest.raises(AudioDeviceError, match="format"):
        catalog.resolve(selection, "input")
    backend.inventory.append(backend.inventory[1].copy())
    assert catalog.discover("input") == []
    with pytest.raises(AudioDeviceError, match="ambiguous"):
        catalog.resolve(selection, "input")


def test_stable_backend_identifier_survives_rename():
    backend = FakeDevices()
    backend.inventory[0]["identifier"] = "id-44"
    catalog = DeviceCatalog(backend)
    selection = DeviceSelection.parse(catalog.discover("input")[0])
    backend.inventory[0]["name"] = "Renamed"
    assert catalog.resolve(selection, "input").device == 0


def test_native_preferences_persist_in_existing_station_store(tmp_path):
    backend = FakeDevices()
    headers = {"x-radio-bridge": "local-ui"}
    url = "/api/v1/native-audio"
    with TestClient(create_app(tmp_path, native_backend=backend), base_url="http://127.0.0.1") as client:
        discovery = client.get(url, params={"refresh": "true"}).json()
        assert discovery["settings"] == {}
        selection = discovery["formats"]["input"][-1]
        save = {"action": "save", "payload": {"direction": "input", "device": selection}}
        assert client.post(url, json=save).status_code == 403
        assert client.post(url, json=save, headers=headers).status_code == 200
        probe = {"action": "probe", "payload": {}}
        result = client.post(url, json=probe, headers=headers)
        assert result.status_code == 200
        assert result.json()["device_test"]["input"].startswith("Opened and started")
        assert backend.read_count == 0 and backend.closed == 1
        assert client.get("/api/v1/status").json()["settings"]["stationName"] == "BASE-01"
    backend.inventory.reverse()
    with TestClient(create_app(tmp_path, native_backend=backend), base_url="http://127.0.0.1") as client:
        assert client.get(url).json()["settings"]["input"] == selection
        assert client.get(url).json()["session"]["state"] == "idle"


def test_gateway_previews_check_real_worker_paths_without_a_peer(tmp_path):
    backend = FakeDevices()
    url = "/api/v1/native-audio"
    with TestClient(create_app(tmp_path, native_backend=backend), base_url="http://127.0.0.1") as client:
        def post(action, **payload):
            response = client.post(url, json={"action": action, "payload": payload},
                                   headers={"x-radio-bridge": "local-ui"})
            response.raise_for_status()
            return response.json()["session"]

        inventory = client.get(url, params={"refresh": "true"}).json()["devices"]
        for direction in ("input", "output"):
            post("save", direction=direction, device=inventory[direction][0]["recommended"])
        for mode, counter, active_state in (("meter", "captured", "monitoring"), ("tone", "played", "tone")):
            assert post("preview", direction=mode)["state"] == active_state
            deadline = monotonic() + 3
            while monotonic() < deadline:
                session = client.get(url).json()["session"]
                if session.get(counter, 0) >= 3 and session["level_live"]:
                    break
                sleep(.02)
            else:
                pytest.fail(f"Native {mode} did not produce audio diagnostics: {session!r}")
            assert not client.get("/api/v1/status").json()["transmitter"]["enabled"]
            assert post("stop")["state"] == "stopped"
        assert backend.closed == 2 and backend.playback_peak > 100


def test_mailbox_bounds_overflow_and_rejects_stale_and_future():
    now = [1.0]
    stats = AudioStats()
    box = Mailbox(stats, lambda: now[0])
    for seq in range(9):
        box.put(Frame("s", seq, 16000, bytes(640), 1.0))
    assert stats.snapshot()["dropped"] == 5 and box.take().sequence == 5
    now[0] = 1.2
    box.put(Frame("s", 9, 16000, bytes(640), 1.3))
    assert box.take() is None and stats.snapshot()["stale"] == 4


class RejectingBroker:
    active_lease = None

    def acquire(self, peer, destination):
        self.active_lease = object()
        return self.active_lease

    def active(self, lease):
        return lease is self.active_lease

    def begin_tx(self, lease):
        return True

    def send(self, lease, data):
        return True

    def receive(self, lease):
        return None

    def release(self, lease):
        if self.active(lease):
            self.active_lease = None


def test_capture_overrun_releases_lease_and_closes_stream():
    async def scenario():
        backend = FakeDevices()
        backend.overflow = True
        catalog = DeviceCatalog(backend)
        config = DeviceSelection.parse(catalog.discover("input")[-1])
        broker = RejectingBroker()
        gateway = NativeGateway()
        gateway.start(broker, "peer", "send", LivePortAudio(catalog, config))
        for _ in range(100):
            if gateway.status()["state"] == "fault":
                break
            await asyncio.sleep(.01)
        before = gateway.status()
        await gateway.stop()
        assert gateway.status()["state"] == "fault", (before, gateway.status(), backend.closed)
        assert gateway.status()["overruns"] >= 1
        assert broker.active_lease is None and backend.closed == 1

    asyncio.run(scenario())



def test_queue_totals_separate_overflow_expiry_call_and_shutdown():
    now = [1.0]
    stats = AudioStats()
    box = Mailbox(stats, lambda: now[0])
    for seq in range(5):
        box.put(Frame("first", seq, 16000, bytes(640), 1.0))
    assert box.take().sequence == 1
    now[0] = 1.2
    box.put(Frame("first", 5, 16000, bytes(640), 1.4))
    assert box.take() is None
    box.put(Frame("new", 0, 16000, bytes(640), 1.2))
    box.clear()
    box.put(Frame("new", 1, 16000, bytes(640), 1.2))
    box.clear(shutdown=True)
    box.put(Frame("new", 2, 16000, bytes(640), 1.2))
    result = stats.snapshot()
    assert result["queue_admitted"] == 7
    assert result["queue_dequeued"] == result["queue_evicted"] == 1
    assert result["queue_stale_admission"] == 1 and result["queue_stale_expired"] == 3
    assert result["queue_call_cleared"] == result["queue_shutdown_cleared"] == 1
    assert result["queue_shutdown_rejected"] == 1
    assert result["queue_depth"] == 0 and result["queue_peak"] == 4
    assert result["dropped"] == 1 and result["stale"] == 4


@pytest.mark.parametrize("device_rate,channels,clock_ratio", [
    (16000, 1, 1.0), (48000, 2, .997), (48000, 1, 1.003),
])
def test_device_clock_paces_playout_with_coarse_host_wakeups(device_rate, channels, clock_ratio):
    from radio_bridge.audio.native_gateway import WorkerIO
    from radio_bridge.audio.sounddevice_io import DeviceFormat

    fmt = DeviceFormat(0, device_rate, channels)
    now = [10.0]
    def clock():
        return now[0]
    stats = AudioStats()
    queue = Mailbox(stats, clock)
    frame_data = encode_le([1000] * 320)
    packet_at = 10.0
    sequence = 0

    def receive_pending():
        nonlocal packet_at, sequence
        while packet_at <= now[0]:
            for _ in range(2):
                queue.put(Frame("session", sequence, 16000, frame_data, packet_at))
                sequence += 1
            packet_at += .04

    class Stop:
        def is_set(self):
            return now[0] >= 14.0

        def wait(self, _requested):
            now[0] += .015625
            receive_pending()

    class Stream:
        active = True
        outstanding = 0.
        last = now[0]

        @property
        def write_available(self):
            self.outstanding = max(0., self.outstanding -
                                   (now[0] - self.last) * fmt.rate * clock_ratio)
            self.last = now[0]
            return int(2 * fmt.samples - self.outstanding)

        def write(self, data):
            assert len(data) == fmt.samples * fmt.channels * 2
            assert self.write_available >= fmt.samples
            self.outstanding += fmt.samples
            return False

    receive_pending()
    LivePortAudio(None, None)._play(WorkerIO("listen", "rx", Stop(), queue, stats, clock),
                                     Stream(), fmt, .04)
    result = stats.snapshot()
    assert result["played"] >= 196
    assert result["queue_evicted"] <= 2
    assert result["queue_peak"] <= 4
    assert result["playout_max_age_ms"] < 150


def test_playout_rejects_frame_that_would_expire_at_device():
    from radio_bridge.audio.native_gateway import WorkerIO
    from radio_bridge.audio.sounddevice_io import DeviceFormat

    class Stop:
        stopped = False

        def is_set(self):
            return self.stopped

    stop = Stop()
    stats = AudioStats()
    clock = lambda: 10.
    queue = Mailbox(stats, clock)
    queue.put(Frame("session", 0, 16000, encode_le([1000] * 320), 9.88))

    class Stream:
        active = True
        write_available = 320

        def write(self, data):
            assert data == bytes(640)
            stop.stopped = True
            return False

    LivePortAudio(None, None)._play(WorkerIO("listen", "rx", stop, queue, stats, clock),
                                     Stream(), DeviceFormat(0, 16000, 1), .04)
    assert stats.snapshot()["stale"] == 1
    assert not stats.snapshot()["played"]



def test_blocking_mme_capture_reenumerates_and_discards_driver_backlog():
    async def scenario():
        backend = FakeDevices(host="MME")
        catalog = DeviceCatalog(backend)
        config = DeviceSelection.parse(catalog.discover("input")[-1])
        backend.inventory.reverse()
        backend.read_backlog = [48000 // 4]
        broker = RejectingBroker()
        gateway = NativeGateway()
        gateway.start(broker, "peer", "send", LivePortAudio(catalog, config))
        async with asyncio.timeout(3):
            while gateway.status()["captured"] < 3:
                await asyncio.sleep(.02)
        await gateway.stop()
        assert gateway.status()["stale"] >= 1
        assert backend.read_count > gateway.status()["captured"]
        assert backend.opened == [("input", 1, "default")]
        assert backend.closed == 1 and broker.active_lease is None

    asyncio.run(scenario())


def test_wasapi_start_errors_keep_host_codes_and_close_failure():
    async def scenario():
        backend = FakeDevices(host="Windows WASAPI")
        backend.start_error = ("Unanticipated host error", -9999, (3, 0, "Host device rejected start"))
        backend.close_error = ("Close failed", -9985)
        catalog = DeviceCatalog(backend)
        format = catalog.discover("output")[-1]
        format["latency"] = "low"
        broker = RejectingBroker()
        gateway = NativeGateway()
        gateway.start(broker, "peer", "listen", LivePortAudio(catalog, DeviceSelection.parse(format)))
        async with asyncio.timeout(3):
            while gateway.status()["state"] != "fault":
                await asyncio.sleep(.02)
        await gateway.stop()
        error = gateway.status()["error"]
        assert "Output start failed" in error and "-9999" in error and "Host device rejected start" in error
        assert "Output close failed" in error and "-9985" in error
        assert backend.opened == [("output", 1, "low")]
        assert backend.closed == 1 and broker.active_lease is None

    asyncio.run(scenario())
