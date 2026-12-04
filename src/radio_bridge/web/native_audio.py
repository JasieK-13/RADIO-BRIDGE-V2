"""Loopback native audio controls backed by the existing station settings store."""
import asyncio
from dataclasses import asdict

from fastapi import HTTPException

from ..audio.device_settings import DeviceCatalog, DeviceSelection
from ..audio.live_portaudio import LivePortAudio, probe_saved_device

_SETTINGS = "native_gateway_audio"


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
            return {direction: catalog.discover(direction) for direction in ("input", "output")}

        try:
            result["formats"] = await asyncio.to_thread(scan)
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
        elif action.action == "start":
            if state.voice is None:
                raise RuntimeError("Peer networking is disabled")
            if direction not in ("send", "listen"):
                raise ValueError("Choose send or listen")
            settings = _saved(state.gateway)
            slot = "input" if direction == "send" else "output"
            if slot not in settings:
                raise ValueError(f"Save an explicit {slot} device before starting")
            selection = DeviceSelection.parse(settings[slot])
            catalog = await asyncio.to_thread(DeviceCatalog, state.native_backend)
            peer = action.payload.get("peer")
            if not isinstance(peer, str) or not peer:
                raise ValueError("Choose a verified connected peer")
            state.native_audio.start(state.voice, peer, direction, LivePortAudio(catalog, selection),
                                     action.payload.get("seconds", 30))
        elif action.action == "stop":
            await state.native_audio.stop()
        elif action.action == "probe":
            if state.native_audio.status()["state"] in ("send", "listen") or (state.voice and state.voice.owner):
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
