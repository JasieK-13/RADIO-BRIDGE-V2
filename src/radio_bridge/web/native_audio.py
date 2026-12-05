"""Loopback native audio controls backed by the existing station settings store."""
import asyncio
from dataclasses import asdict
import logging

from fastapi import HTTPException

from ..audio.device_settings import DeviceCatalog, DeviceSelection, logical_endpoints
from ..audio.live_portaudio import LivePortAudio, probe_saved_device
from ..audio.squelch import GateSettings

_SETTINGS = "native_gateway_audio"
log = logging.getLogger(__name__)


def log_transition(gateway, state):
    try:
        with gateway.lock, gateway.store.connect() as db:
            gateway.event(db, "SYSTEM", f"Native gateway {state}")
    except Exception:
        log.exception("Could not record native gateway transition")


def _saved(gateway):
    with gateway.lock, gateway.store.connect() as db:
        return gateway.store.setting(db, _SETTINGS, {})


def _save(gateway, direction, value):
    with gateway.lock, gateway.store.connect() as db:
        selections = gateway.store.setting(db, _SETTINGS, {})
        selections[direction] = value
        gateway.store.set_setting(db, _SETTINGS, selections)


def _describe(state):
    voice = state.voice
    routes = voice.routes() if voice else []
    return {"settings": _saved(state.gateway), "session": state.native_audio.status(),
            "peers": [{"id": route["peer"], "name": route["name"]} for route in routes if route["to"] is None]}


def _check_local(request):
    if not request.client or request.client.host not in ("127.0.0.1", "::1", "testclient"):
        raise HTTPException(403, "Native audio controls are local only")


async def status(request, refresh):
    _check_local(request)
    state = request.app.state
    result = _describe(state)
    if refresh:
        def scan():
            catalog = DeviceCatalog(state.native_backend)
            return {direction: catalog.discover(direction, include_defaults=True)
                    for direction in ("input", "output")}

        try:
            formats = await asyncio.to_thread(scan)
            result["devices"] = {slot: logical_endpoints(rows, result["settings"].get(slot))
                                 for slot, rows in formats.items()}
            result["formats"] = {slot: [{k: v for k, v in row.items() if k != "default_rate"} for row in rows]
                                 for slot, rows in formats.items()}
        except (RuntimeError, ValueError) as exc:
            result["device_error"] = str(exc)
    return result


async def actions(request, action):
    _check_local(request)
    state = request.app.state
    direction = action.payload.get("direction")
    try:
        if action.action == "save":
            if direction not in ("input", "output"):
                raise ValueError("Choose input or output")
            selection = DeviceSelection.parse(action.payload.get("device"))

            def validate():
                catalog = DeviceCatalog(state.native_backend)
                catalog.resolve(selection, direction)

            await asyncio.to_thread(validate)
            _save(state.gateway, direction, asdict(selection))
        elif action.action == "save_gate":
            _save(state.gateway, "gate", asdict(GateSettings.parse(action.payload.get("settings"))))
        elif action.action in ("start", "arm", "preview"):
            preview = action.action == "preview"
            manual = action.action == "start"
            if state.voice is None and not preview:
                raise RuntimeError("Peer networking is disabled")
            allowed = ("meter", "tone") if preview else ("send", "listen") if manual else ("forward", "receive")
            if direction not in allowed:
                raise ValueError("Choose a valid native gateway mode")
            if preview and state.voice and state.voice.owner:
                raise RuntimeError("Stop active voice before testing a device")
            settings = _saved(state.gateway)
            slot = "input" if direction in ("send", "forward", "meter") else "output"
            if slot not in settings:
                raise ValueError(f"Save an explicit {slot} device before starting")
            selection = DeviceSelection.parse(settings[slot])
            catalog = DeviceCatalog(state.native_backend)
            endpoint = LivePortAudio(catalog, selection)
            peer = action.payload.get("peer")
            if not preview and (not isinstance(peer, str) or not peer):
                raise ValueError("Choose a verified connected peer")
            if preview:
                state.native_audio.preview(endpoint, direction)
            elif manual:
                state.native_audio.start(state.voice, peer, direction, endpoint, action.payload.get("seconds", 30))
            else:
                state.native_audio.arm(state.voice, peer, direction, endpoint,
                                       GateSettings.parse(settings.get("gate", {})))
        elif action.action == "stop":
            await state.native_audio.stop()
        elif action.action == "probe":
            if state.native_audio.active() or (state.voice and state.voice.owner):
                raise RuntimeError("Stop active voice before testing saved audio devices")
            settings = _saved(state.gateway)
            if not settings:
                raise ValueError("Save at least one device before testing")

            def probe():
                catalog = DeviceCatalog(state.native_backend)
                results = {}
                for slot in ("input", "output"):
                    if slot in settings:
                        try:
                            selection = DeviceSelection.parse(settings[slot])
                            results[slot] = "Opened and started · " + probe_saved_device(catalog, selection, slot)
                        except (ValueError, RuntimeError) as exc:
                            results[slot] = str(exc)
                return results

            results = await asyncio.to_thread(probe)
            return {**_describe(state), "device_test": results}
        else:
            raise ValueError("Unknown native audio action")
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return _describe(state)
