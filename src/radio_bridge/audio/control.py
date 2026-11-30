"""Optional local-only audio bench control. No RF or peer routing."""
from threading import Event, RLock, Thread

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, StrictBool
from .monitor import monitor

def audio_backend():
    import sounddevice
    return sounddevice

class AudioControl:
    def __init__(self, backend=audio_backend, runner=monitor):
        self._backend = backend
        self._runner = runner
        self._lock = RLock()
        self._thread = None
        self._stop = Event()
        self._state = "idle"
        self._stats = {}
        self._error = None

    def devices(self):
        sd = self._backend()
        inputs, outputs = [], []
        hosts = sd.query_hostapis()
        for i, dev in enumerate(sd.query_devices()):
            name = dev["name"]
            label = name + " — " + hosts[dev["hostapi"]]["name"]
            item = {"id": i, "label": label}
            if dev["max_input_channels"] and "cable output" in name.lower():
                inputs.append(item)
            if dev["max_output_channels"] and not any(word in name.lower() for word in
                    ("cable", "virtual", "voicemeeter", "loopback", "steam", "mapper", "spdif", "s/pdif")):
                outputs.append(item)
        return {"inputs": inputs, "outputs": outputs}

    def status(self):
        with self._lock:
            return {"state": self._state, "stats": dict(self._stats), "error": self._error,
                    "rf_enabled": False, "network_audio": False}

    def start(self, input_id, output_id, seconds, confirmed):
        if confirmed is not True:
            raise ValueError("Explicit local audio confirmation required")
        if type(seconds) is not int or not 1 <= seconds <= 120:
            raise ValueError("Duration must be 1–120 seconds")
        if type(input_id) is not int or type(output_id) is not int or min(input_id, output_id) < 0 or input_id == output_id:
            raise ValueError("Select distinct explicit devices")
        with self._lock:
            if self._thread and self._thread.is_alive():
                raise RuntimeError("Audio monitor already active")
            self._stop = Event()
            self._state = "starting"
            self._stats = {}
            self._error = None
            self._thread = Thread(target=self._run, args=(input_id, output_id, seconds),
                                  name="local-audio-monitor", daemon=True)
            self._thread.start()
            return self.status()

    def _report(self, stats):
        with self._lock:
            if self._state == "starting":
                self._state = "running"
            self._stats = dict(stats)

    def _run(self, input_id, output_id, seconds):
        try:
            self._runner(self._backend(), input_id, output_id, seconds, confirmed=True,
                         stop_event=self._stop, report=self._report)
        except Exception as exc:
            with self._lock:
                self._state = "fault"
                self._error = str(exc)[:300]
        else:
            with self._lock:
                self._state = "stopped"

    def stop(self):
        with self._lock:
            if self._state in ("starting", "running"):
                self._state = "stopping"
                self._stop.set()
            return self.status()

    def close(self):
        self.stop()
        with self._lock:
            thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=3)

class MonitorStart(BaseModel):
    input_id: int = Field(ge=0, strict=True)
    output_id: int = Field(ge=0, strict=True)
    seconds: int = Field(default=30, ge=1, le=120, strict=True)
    confirmed: StrictBool

router = APIRouter(prefix="/api/v1/audio")

@router.get("/devices")
def devices(request: Request):
    try:
        return request.app.state.audio.devices()
    except Exception as exc:
        raise HTTPException(503, str(exc)[:300]) from exc

@router.get("/status")
def status(request: Request):
    return request.app.state.audio.status()

@router.post("/start")
def start(body: MonitorStart, request: Request):
    try:
        return request.app.state.audio.start(body.input_id, body.output_id, body.seconds, body.confirmed)
    except (ValueError, RuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc

@router.post("/stop")
def stop(request: Request):
    return request.app.state.audio.stop()
