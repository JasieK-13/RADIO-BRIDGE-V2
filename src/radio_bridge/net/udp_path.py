"""Experimental UDP hole-punching probe (CR-20261130-ICE-UDP, concept stage).

This does **not** carry private data and does not replace the TCP control link.
It proves whether two stations behind NAT can open a direct UDP path:

1. each side binds a UDP socket and learns its public endpoint with STUN on
   that same socket;
2. endpoints and one-time tokens are exchanged over the already-authenticated
   TCP link;
3. both sides send token-carrying probes to the other endpoint;
4. the first valid reply marks the path open and RTT is measured.

Only probe/reply datagrams are exchanged. Anything else is ignored, so a wrong
token, a stale endpoint or a scanner cannot inject traffic. DTLS and a real ICE
stack remain the plan for carrying the control channel.
"""
import asyncio
import json
import logging
import os
import socket
import struct
import time

log = logging.getLogger("radio_bridge.net")

PROBE_INTERVAL = 3.0
STUN_TIMEOUT = 2.0


class UdpPath(asyncio.DatagramProtocol):
    """Token-authenticated probe path; reports open/closed and RTT."""

    def __init__(self, peer_id, token, interval=PROBE_INTERVAL):
        self.peer_id = peer_id
        self.token = token
        self.interval = interval
        self.transport = None
        self.peer = None
        self.peer_token = None
        self.state = "waiting"
        self.rtt_ms = None
        self.on_open = None
        self.on_state = None
        self._seq = 0
        self._sent = {}
        self._task = None
        self._stun = None

    # -- lifecycle ---------------------------------------------------------

    def start(self, loop, on_open, on_state):
        self.on_open = on_open
        self.on_state = on_state
        self._task = loop.create_task(self._loop())

    def close(self):
        if self._task is not None:
            self._task.cancel()
            self._task = None
        if self.transport is not None:
            self.transport.close()
            self.transport = None

    def connect_to(self, ip, port, token):
        self.peer = (ip, port)
        self.peer_token = token
        if self.state == "waiting":
            self._set_state("probing")

    # -- STUN on the same socket ------------------------------------------

    async def discover(self, host, port, timeout=STUN_TIMEOUT):
        transaction = os.urandom(12)
        loop = asyncio.get_running_loop()
        future = loop.create_future()
        self._stun = (transaction, future)
        # Resolve first: asyncio datagram transports do not accept hostnames
        # here (the datagram is silently dropped on Windows).
        try:
            address = socket.gethostbyname(host)
        except OSError:
            self._stun = None
            return None
        self.transport.sendto(struct.pack("!HHI", 0x0001, 0, 0x2112A442) + transaction,
                              (address, port))
        try:
            data = await asyncio.wait_for(future, timeout)
        except asyncio.TimeoutError:
            return None
        finally:
            self._stun = None
        length = min(struct.unpack("!H", data[2:4])[0], len(data) - 20)
        offset = 20
        while offset + 4 <= 20 + length:
            attr_type, attr_len = struct.unpack("!HH", data[offset:offset + 4])
            value = data[offset + 4:offset + 4 + attr_len]
            if attr_type == 0x0020 and len(value) >= 8 and value[1] == 0x01:
                mapped_port = struct.unpack("!H", value[2:4])[0] ^ 0x2112
                address = bytes(b ^ m for b, m in zip(value[4:8], b"\x21\x12\xa4\x42"))
                return socket.inet_ntoa(address), mapped_port
            offset += 4 + attr_len + ((4 - attr_len % 4) % 4)
        return None

    # -- datagrams ---------------------------------------------------------

    def datagram_received(self, data, addr):
        pending = self._stun
        if pending is not None and len(data) >= 20 and data[0:2] == b"\x01\x01":
            transaction, future = pending
            if data[8:20] == transaction and not future.done():
                future.set_result(data)
                return
        try:
            message = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return
        if not isinstance(message, dict):
            return
        # The peer proves it knows the token we published over the TLS link.
        if self.peer_token is None or message.get("token") != self.peer_token:
            return
        kind = message.get("t")
        if kind == "probe":
            seq = message.get("seq")
            if isinstance(seq, int):
                self._send({"t": "reply", "token": self.token, "seq": seq}, addr)
        elif kind == "reply":
            seq = message.get("seq")
            sent = self._sent.pop(seq, None) if isinstance(seq, int) else None
            if sent is not None:
                self.rtt_ms = round((time.monotonic() - sent) * 1000, 1)
            if self.state != "open":
                self.peer = addr
                self._set_state("open")
                if self.on_open:
                    self.on_open(self.peer_id, addr, self.rtt_ms)

    def _send(self, payload, addr):
        if self.transport is not None:
            try:
                self.transport.sendto(json.dumps(payload).encode("utf-8"), addr)
            except OSError:
                pass

    def _set_state(self, state):
        self.state = state
        if self.on_state:
            self.on_state(self.peer_id, state, self.rtt_ms)

    async def _loop(self):
        while True:
            if self.peer is not None and self.peer_token:
                self._seq += 1
                self._sent[self._seq] = time.monotonic()
                self._send({"t": "probe", "token": self.token,
                            "seq": self._seq}, self.peer)
                while len(self._sent) > 32:
                    self._sent.pop(min(self._sent))
            await asyncio.sleep(self.interval)


async def open_path(peer_id, stun_host, stun_port, on_open, on_state, port=0,
                     interval=PROBE_INTERVAL):
    """Bind a UDP socket, learn its public endpoint, start probing.

    Returns ``(path, info)`` where info carries the endpoint and token to send
    over the authenticated control link. ``stun_host=None`` skips discovery
    (used by tests).
    """
    token = os.urandom(16).hex()

    def factory():
        return UdpPath(peer_id, token, interval)

    loop = asyncio.get_running_loop()
    transport, path = await loop.create_datagram_endpoint(
        factory, local_addr=("0.0.0.0", port), family=socket.AF_INET)
    path.transport = transport
    path.start(loop, on_open, on_state)
    local_port = transport.get_extra_info("sockname")[1]
    endpoint = await path.discover(stun_host, stun_port) if stun_host else None
    if endpoint is None:
        log.info("UDP path: STUN lookup failed; probing with the local port only")
        endpoint = (None, local_port)
    return path, {"ip": endpoint[0], "port": endpoint[1], "token": token}
