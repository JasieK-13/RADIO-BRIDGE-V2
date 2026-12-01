"""Experimental PC PTT over the existing TLS peer links, not RF."""
import asyncio
import base64
import time
import uuid
from collections import deque

CAP = "voice_pcm1"
BLOCK = 1280  # 16 kHz mono s16le, 40 ms
MAX_AGE = .20
GAP = .45
MAX_CALL = 60

def valid_voice(m):
    if type(m.get("seq")) is not int or m["seq"] < 0:
        return "invalid voice sequence"
    if type(m.get("call")) is not str or len(m["call"]) != 32:
        return "invalid voice call"
    try:
        if any(c not in "0123456789abcdef" for c in m["call"]):
            return "invalid voice call"
        if m.get("kind") not in ("data", "end"):
            return "invalid voice kind"
        for name in ("to", "origin"):
            v = m.get(name)
            if v is not None and (not isinstance(v, str) or not 1 <= len(v) <= 32 or not v.isprintable()):
                return "invalid voice route"
        p = m.get("pcm", "")
        if not isinstance(p, str) or len(p) > 1708:
            return "invalid voice block"
        if m["kind"] == "end":
            return None if not p else "unexpected voice data"
        if len(base64.b64decode(p, validate=True)) != BLOCK:
            return "invalid voice block"
    except (ValueError, TypeError):
        return "invalid voice block"
    return None

class Voice:
    """All state is on the manager's event loop. Audio is never persisted."""
    def __init__(self, manager):
        self.manager = manager
        self.owner = None
        self.selected = None
        self.relay = False
        self.tx = None
        self.rx = None
        self.audio = deque(maxlen=4)
        self.error = ""
        self.tx_last = 0.
        self.tx_started = 0.
        self.rx_last = 0.
        self.rx_started = 0.
        self.ended = deque(maxlen=64)

    def trusted(self, link):
        if link is None or link.closed:
            return False
        peer = self.manager.peers.get(link.peer_id, {})
        return (self.manager.links.get(link.peer_id) is link and
                peer.get("enabled", True) and peer.get("verified") is True and
                peer.get("fingerprint") == link.remote_fingerprint and CAP in link.remote_caps)

    def blocked_routes(self):
        """Explain why connected peers cannot carry voice; never grant trust here."""
        result = []
        for pid, link in self.manager.links.items():
            if link.closed or self.trusted(link):
                continue
            peer = self.manager.peers.get(pid, {})
            if not peer.get("enabled", True):
                reason = "Peer disabled"
            elif CAP not in link.remote_caps:
                reason = "Remote needs basic-voice update"
            elif peer.get("fingerprint") != link.remote_fingerprint:
                reason = "Fingerprint mismatch or not pinned"
            elif peer.get("verified") is not True:
                reason = "Verify fingerprint in Server / Peers"
            else:
                reason = "Voice route unavailable"
            result.append({"peer":pid,"name":link.remote_name or link.remote_id,"reason":reason})
        return result

    def routes(self):
        result = []
        for pid, link in self.manager.links.items():
            if not self.trusted(link):
                continue
            result.append({"peer": pid, "to": None, "name": link.remote_name or link.remote_id})
            for entry in self.manager._via.get(pid, []):
                if entry.get("id") and entry["id"] != self.manager.station_id:
                    result.append({"peer": pid, "to": entry["id"], "name": (entry.get("name") or entry["id"])+" (via hub)"})
        return result

    def route(self, peer, dest):
        if any(r["peer"] == peer and r["to"] == dest for r in self.routes()):
            return self.manager.links.get(peer)
        return None

    def select(self, peer, dest):
        self.stop_tx()
        self.stop_rx()
        self.selected = (peer, dest) if self.route(peer, dest) else None
        self.error = "" if self.selected else "Choose a connected, verified voice peer."

    def start_tx(self):
        self.tick()
        if self.tx or self.rx or not self.selected:
            self.error = "Voice busy or no peer selected."
            return False
        peer, dest = self.selected
        link = self.route(peer, dest)
        if not link:
            self.error = "Voice peer unavailable."
            return False
        now = time.monotonic()
        self.tx = (link, dest, uuid.uuid4().hex)
        self.tx_started = self.tx_last = now
        self.error = ""
        return True

    def feed(self, raw):
        self.tick()
        if not self.tx or len(raw) != BLOCK:
            return
        link, dest, call = self.tx
        self.tx_last = time.monotonic()
        link.send_voice({"type":"VOICE","session":link.session,"kind":"data","call":call,
                         "to":dest,"pcm":base64.b64encode(raw).decode("ascii")})

    def stop_tx(self):
        if self.tx:
            link, dest, call = self.tx
            self.tx = None
            link.send_voice({"type":"VOICE","session":link.session,"kind":"end","call":call,"to":dest})

    def stop_rx(self):
        if self.rx:
            self.ended.append(self.rx)
        self.rx = None
        self.audio.clear()

    def tick(self):
        now = time.monotonic()
        if self.selected and not self.route(*self.selected):
            self.stop_tx()
            self.stop_rx()
            self.selected = None
        if self.tx and (not self.trusted(self.tx[0]) or
                        now-self.tx_last > GAP or now-self.tx_started > MAX_CALL):
            self.stop_tx()
        if self.rx and (not self.trusted(self.rx[0]) or
                        now-self.rx_last > GAP or now-self.rx_started > MAX_CALL):
            self.stop_rx()

    def incoming(self, link, m):
        self.tick()
        if not self.trusted(link):
            return
        dest, origin = m.get("to"), m.get("origin")
        if dest and dest != self.manager.station_id:
            # Only explicitly enabled single-hop relay; origin comes from the authenticated link.
            if not self.relay or origin:
                return
            target = next((l for l in self.manager.links.values()
                           if l is not link and l.remote_id == dest and self.trusted(l)), None)
            if target:
                target.send_voice({**m,"session":target.session,"origin":link.remote_id})
            return
        if not self.owner or not self.selected or self.tx:
            return
        peer, selected_dest = self.selected
        if peer != link.peer_id or (origin or None) != selected_dest:
            return
        if origin and dest != self.manager.station_id:
            return
        key = (link, origin, m["call"])
        if m["kind"] == "end":
            if self.rx == key:
                self.stop_rx()
            else:
                self.ended.append(key)
            return
        if key in self.ended or (self.rx and self.rx != key):
            return
        now = time.monotonic()
        if not self.rx:
            self.rx = key
            self.rx_started = now
        self.rx_last = now
        self.audio.append((now, base64.b64decode(m["pcm"], validate=True)))

    def status(self):
        self.tick()
        return {"type":"status","routes":self.routes(),"blocked":self.blocked_routes(),"tx":bool(self.tx),
                "rx":bool(self.rx),"relay":self.relay,"error":self.error,
                "selected":list(self.selected) if self.selected else None}

    def detach(self):
        self.stop_tx()
        self.stop_rx()
        self.selected = None
        self.relay = False
        self.owner = None

    async def browser(self, ws):
        if self.owner is not None:
            await ws.close(code=1008)
            return
        self.owner = ws
        try:
            await ws.accept()
            async def receive():
                import json
                while True:
                    m = await ws.receive()
                    if m["type"] == "websocket.disconnect":
                        return
                    raw = m.get("bytes")
                    if raw is not None:
                        if len(raw) != BLOCK:
                            return
                        self.feed(raw)
                        continue
                    try:
                        txt = m.get("text","")
                        if len(txt) > 1024:
                            return
                        cmd = json.loads(txt)
                        if not isinstance(cmd, dict):
                            return
                    except (ValueError, TypeError):
                        return
                    action = cmd.get("action")
                    if action == "select":
                        self.select(cmd.get("peer"),cmd.get("to"))
                    elif action == "start":
                        self.start_tx()
                    elif action == "stop":
                        self.stop_tx()
                    elif action == "relay":
                        self.relay = cmd.get("enabled") is True
            async def send():
                last = None
                while True:
                    status = self.status()
                    if status != last:
                        await asyncio.wait_for(ws.send_json(status),.5)
                        last = status
                    if self.audio:
                        stamp, data = self.audio.popleft()
                        if time.monotonic()-stamp <= MAX_AGE:
                            await asyncio.wait_for(ws.send_bytes(data),.5)
                    else:
                        await asyncio.sleep(.02)
            tasks = [asyncio.create_task(receive()),asyncio.create_task(send())]
            try:
                await asyncio.wait(tasks,return_when=asyncio.FIRST_COMPLETED)
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks,return_exceptions=True)
        finally:
            self.detach()
            try:
                await ws.close()
            except Exception:
                pass
