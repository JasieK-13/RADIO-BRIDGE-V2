import asyncio
import math

import pytest
from fastapi.testclient import TestClient

from fake_native_devices import FakeDevices
from radio_bridge.audio.device_settings import DeviceCatalog, DeviceSelection
from radio_bridge.audio.live_portaudio import LivePortAudio
from radio_bridge.audio.native_gateway import AudioStats, Mailbox, NativeGateway
from radio_bridge.audio.pcm import Frame
from radio_bridge.audio.resample import StreamingResampler, encode_le, samples_le
from radio_bridge.audio.sounddevice_io import AudioDeviceError
from radio_bridge.web.server import create_app


def tone(rate, frequency, sequence, session="tone"):
    count = rate // 50
    return Frame(session, sequence, rate, encode_le(
        round(12000 * math.sin(2 * math.pi * frequency * (sequence * count + i) / rate))
        for i in range(count)), 1.0)


def rms(frame):
    samples = samples_le(frame.data)
    return math.sqrt(sum(value**2 for value in samples) / len(samples))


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
