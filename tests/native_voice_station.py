"""Test-only loopback process exposing a native adapter to the test driver."""
import sys
from pathlib import Path

import uvicorn

from radio_bridge.audio.endpoints import ToneSource
from radio_bridge.audio.pipeline import AudioPipeline
from radio_bridge.audio.voice_adapter import NativeVoiceAdapter
from radio_bridge.web.server import create_app
from fake_native_devices import FakeDevices


def run(directory, port, net_port, device_rate=None):
    backend = FakeDevices(rate=device_rate, channels=1 if device_rate == 16000 else 2) if device_rate else None
    app = create_app(directory, net_port=net_port, stun=False, native_backend=backend)
    pipeline = adapter = None

    @app.post("/_test/native")
    async def native(command: str, peer: str = "", gain: int = 0):
        nonlocal pipeline, adapter
        broker = app.state.voice
        if command == "status":
            return broker.status()
        if command == "device_stats" and backend:
            return {"peak": backend.playback_peak, "played": backend.non_silent_frames, "closed": backend.closed}
        if command == "gain" and backend:
            backend.input_gain = gain
            return {"ok": True}
        if command == "remove" and backend:
            backend.input_removed = True
            return {"ok": True}
        try:
            if command == "open":
                candidate = NativeVoiceAdapter(broker, peer)
                candidate_pipeline = AudioPipeline(candidate)
                candidate_pipeline.start(ToneSource(2))
                pipeline, adapter = candidate_pipeline, candidate
            elif command == "tone":
                adapter.begin_tx()
                while pipeline.capture():
                    pipeline.play()
            elif command == "poll":
                return [frame.data.hex() for frame in adapter.poll()]
            elif command == "end":
                adapter.end_tx()
            elif command == "stop":
                pipeline.stop()
                return pipeline.diagnostics()
        except (ConnectionError, RuntimeError) as error:
            return {"error": type(error).__name__}
        return {"ok": True}

    # The production static mount is the catch-all. Place the test driver first.
    app.router.routes.insert(0, app.router.routes.pop())
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), *map(int, sys.argv[4:]))
