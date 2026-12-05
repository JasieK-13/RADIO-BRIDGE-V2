from asyncio import Lock
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import FastAPI, HTTPException, Request, WebSocket
from fastapi.staticfiles import StaticFiles
from starlette.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from ..core.state import Gateway, InvalidAction
from ..audio.native_gateway import NativeGateway
from ..decoders.discovery import discover
from ..net.manager import LinkManager
from . import native_audio

class Action(BaseModel):
    action: str = Field(max_length=40)
    payload: dict = Field(default_factory=dict)

def create_app(directory=None, net_port=0, net_bind="127.0.0.1", wan_direct=False,
               allow_public_peers=None, stun=True, stun_host=None, stun_port=None,
               udp_path=False, shutdown=None, *, native_backend=None):
    @asynccontextmanager
    async def lifespan(app):
        gateway = Gateway(directory)
        manager = None
        app.state.gateway = gateway
        app.state.voice = None
        app.state.native_backend = native_backend
        app.state.native_audio = NativeGateway(on_state=lambda state: native_audio.log_transition(gateway, state))
        app.state.native_controls = Lock()
        try:
            # CR-20261130-open-trust: these development builds allow public peer
            # hosts without a flag. The parameter remains so tests and future
            # builds can close it again, and `--wan-direct` still controls the
            # UPnP mapping/STUN lookup.
            if allow_public_peers is not None:
                gateway.allow_public_peers = bool(allow_public_peers)
            if net_port:
                # NET-0/1 peer control (CR-20261130-network-first): disabled by
                # default; LAN binding only via explicit --net-bind
                # (CR-20261130-lan-binding). --wan-direct opts into UPnP/STUN
                # (CR-20261130-wan-direct-upnp).
                manager = LinkManager(directory)
                gateway.attach_network(manager)
                app.state.voice = manager.voice
                await manager.start(net_port, bind=net_bind, wan_direct=wan_direct,
                                    stun=stun, stun_host=stun_host,
                                    stun_port=stun_port, udp_path=udp_path)
            yield
        finally:
            try:
                await app.state.native_audio.stop()
            finally:
                if manager is not None:
                    await manager.stop()
                gateway.stop()

    app = FastAPI(title="Radio Bridge V2", version="0.1.0", lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

    @app.middleware("http")
    async def local_api(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            origin = request.headers.get("origin")
            if origin:
                try:
                    parsed = urlsplit(origin)
                    if parsed.scheme != request.url.scheme or parsed.netloc != request.url.netloc:
                        return JSONResponse({"detail": "Origin not allowed"}, status_code=403)
                except ValueError:
                    return JSONResponse({"detail": "Invalid origin"}, status_code=403)
            if request.method not in ("GET", "HEAD") and request.headers.get("x-radio-bridge") != "local-ui":
                return JSONResponse({"detail": "Local UI header required"}, status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.get("/api/v1/status")
    def status(request: Request):
        return request.app.state.gateway.snapshot()

    @app.get("/api/v1/diagnostics")
    def diagnostics():
        return {"mode": "simulation", "rf_enabled": False, "tools": discover()}

    @app.post("/api/v1/shutdown")
    def shutdown_station(request: Request):
        # Loopback UI only: stop the server so the lifespan can remove the
        # UPnP mapping and close links cleanly.
        client = (request.client.host if request.client else "") or ""
        if client not in ("127.0.0.1", "::1", "testclient"):
            raise HTTPException(403, "shutdown is local only")
        if shutdown is None:
            raise HTTPException(409, "shutdown is not available")
        shutdown()
        return {"ok": True}

    @app.post("/api/v1/actions")
    def dispatch(action: Action, request: Request):
        try:
            return request.app.state.gateway.dispatch(action.action, action.payload)
        except InvalidAction as exc:
            raise HTTPException(400, str(exc)) from exc

    @app.get("/api/v1/native-audio")
    async def native_status(request: Request, refresh: bool = False):
        return await native_audio.status(request, refresh)

    @app.post("/api/v1/native-audio")
    async def native_action(action: Action, request: Request):
        async with request.app.state.native_controls:
            return await native_audio.actions(request, action)

    @app.websocket("/api/v1/voice")
    async def voice_socket(ws: WebSocket):
        # WebSocket upgrades do not pass the HTTP middleware; check local origin explicitly.
        host = ws.headers.get("host", "")
        origin = ws.headers.get("origin", "")
        if (not ws.client or ws.client.host not in ("127.0.0.1", "::1") or
                host not in ("localhost", "127.0.0.1", "localhost:"+str(ws.url.port), "127.0.0.1:"+str(ws.url.port)) or
                origin != "http://"+host or ws.app.state.voice is None):
            await ws.close(code=1008)
            return
        await ws.app.state.voice.browser(ws)

    app.mount("/", StaticFiles(directory=Path(__file__).parent / "static", html=True), name="ui")
    return app
