"""Temporary synthetic tone smoke over a trusted Tailscale overlay only."""
import argparse
import hmac
import ipaddress
import json
import math
import os
from pathlib import Path
import secrets
import shutil
import socket
import struct
import subprocess
import time

from .capture_bench import RATE, SAMPLES
from .loopback_voice import BLOCK, HEADER, MAX_FRAMES, packet, prompt_code, receive_exact, tone
from .monitor import speaker_block

PORT = 18765
AGE_LIMIT = .25
OVERLAY = ipaddress.IPv4Network("100.64.0.0/10")
CLOCK = struct.Struct("!d")

def overlay_ip(value):
    addr = ipaddress.IPv4Address(value)
    if addr not in OVERLAY:
        raise ValueError("Use a Tailscale IPv4 address, not a public or LAN IP")
    return str(addr)

def tailscale_cli():
    path = shutil.which("tailscale")
    if not path and os.name == "nt":
        candidate = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tailscale" / "tailscale.exe"
        if candidate.is_file():
            path = str(candidate)
    if not path:
        raise ValueError("Tailscale CLI not found")
    return path

def check_addresses(local, peer, status):
    local, peer = overlay_ip(local), overlay_ip(peer)
    if local == peer or status.get("BackendState") != "Running":
        raise ValueError("Tailscale must be connected, with two distinct devices")
    if local not in (status.get("Self") or {}).get("TailscaleIPs", []):
        raise ValueError("Local IP does not belong to this Tailscale device")
    if not any(peer in p.get("TailscaleIPs", []) for p in (status.get("Peer") or {}).values()):
        raise ValueError("Peer IP not found in this device's Tailscale peer list")
    return local, peer

def addresses(local, peer):
    result = subprocess.run([tailscale_cli(), "status", "--json"], capture_output=True,
                            text=True, encoding="utf-8", timeout=10, check=True)
    return check_addresses(local, peer, json.loads(result.stdout))

def clock_bounds(before, sender, after):
    if not all(math.isfinite(v) for v in (before,sender,after)) or not 0 <= after-before < AGE_LIMIT:
        raise ValueError("Clock handshake too slow or invalid; retry")
    return before-sender, after-sender

def decode_remote(data, last, bounds, now):
    if len(data) != HEADER.size + BLOCK:
        raise ValueError("Invalid audio frame size")
    seq, stamp = HEADER.unpack_from(data)
    low, high = bounds
    if seq != last+1 or seq >= MAX_FRAMES or not math.isfinite(stamp):
        raise ValueError("Invalid audio sequence or timestamp")
    if stamp+low > now+.05:
        raise ValueError("Invalid remote clock timestamp")
    return seq, data[HEADER.size:], now-(stamp+low) >= AGE_LIMIT

def configure_socket(sock):
    sock.settimeout(5)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

def receive(sd, local, peer, port, output, *, transport_label="Tailscale"):
    if output < 0:
        raise ValueError("Choose a physical audio output")
    info = sd.query_devices(output)
    if any(word in info["name"].lower() for word in
           ("cable","virtual","steam","mapper","voicemeeter","loopback","spdif","s/pdif")):
        raise ValueError("Use physical speakers/headphones")
    channels = min(2, info["max_output_channels"])
    if channels < 1:
        raise ValueError("Not an output device")
    sd.check_output_settings(device=output, channels=channels, dtype="int16", samplerate=RATE)
    print("Output:", info["name"], flush=True)
    if input("Confirm speakers/headphones only and all RF output disconnected. Type YES: ").strip() != "YES":
        return
    token = secrets.token_hex(16)
    with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as server:
        server.bind((local,port))
        server.listen(1)
        server.settimeout(180)
        print(f"Station 2 listening on {transport_label} only:", local, port, flush=True)
        print("Share this one-time code privately:",token,flush=True)
        print("Waiting for Station 1 (3 minutes maximum).",flush=True)
        conn, addr = server.accept()
        with conn:
            if addr[0] != peer:
                raise ValueError("Connection from unexpected peer IP")
            configure_socket(conn)
            received = receive_exact(conn,32)
            if received is None or not hmac.compare_digest(received,token.encode("ascii")):
                raise ValueError("Incorrect session code")
            with sd.RawOutputStream(device=output,channels=channels,dtype="int16",
                                    samplerate=RATE,blocksize=SAMPLES) as out:
                before = time.monotonic()
                conn.sendall(b"TS")
                reply = receive_exact(conn,CLOCK.size)
                after = time.monotonic()
                if reply is None:
                    raise ValueError("No clock response")
                bounds = clock_bounds(before,CLOCK.unpack(reply)[0],after)
                conn.sendall(b"OK")
                print(f"Connected; clock handshake {(after-before)*1000:.0f} ms (not audio latency).",flush=True)
                last = -1
                played = stale = underflow = 0
                deadline = time.monotonic()+35
                while time.monotonic()<deadline and last+1<MAX_FRAMES:
                    data = receive_exact(conn,HEADER.size+BLOCK)
                    if data is None:
                        break
                    last, pcm, expired = decode_remote(data,last,bounds,time.monotonic())
                    if expired:
                        stale += 1
                        continue
                    underflow += bool(out.write(speaker_block(pcm,channels)))
                    played += 1
                print(f"Station 2: received={last+1}, played={played}, stale={stale}, output_underflow={underflow}",flush=True)
    print("Session closed. No recording retained.",flush=True)

def send(local,peer,port,seconds):
    if not 1<=seconds<=30:
        raise ValueError("Choose 1–30 seconds")
    code=prompt_code()
    with socket.create_connection((peer,port),timeout=5,source_address=(local,0)) as conn:
        configure_socket(conn)
        conn.sendall(code.encode("ascii"))
        if receive_exact(conn,2)!=b"TS":
            raise ValueError("Receiver rejected connection")
        conn.sendall(CLOCK.pack(time.monotonic()))
        if receive_exact(conn,2)!=b"OK":
            raise ValueError("Receiver rejected clock handshake")
        start=time.monotonic()
        for seq in range(seconds*50):
            delay=start+seq*.02-time.monotonic()
            if delay>0:
                time.sleep(delay)
            if time.monotonic()-start-seq*.02>AGE_LIMIT:
                raise RuntimeError("Sender stalled; stop instead of replaying backlog")
            conn.sendall(packet(seq,tone(seq)))
        conn.shutdown(socket.SHUT_WR)
        print(f"Station 1: sent {seconds*50} synthetic frames.",flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("role",choices=("send","receive"))
    p.add_argument("--local",required=True)
    p.add_argument("--peer",required=True)
    p.add_argument("--port",type=int,default=PORT)
    p.add_argument("--output",type=int)
    p.add_argument("--seconds",type=int,default=10)
    a=p.parse_args()
    try:
        if not 1024<=a.port<=65535:
            raise ValueError("Invalid port")
        local,peer=addresses(a.local,a.peer)
        if a.role=="receive":
            if a.output is None:
                raise ValueError("Specify --output device ID")
            import sounddevice as sd
            receive(sd,local,peer,a.port,a.output)
        else:
            send(local,peer,a.port,a.seconds)
    except (Exception,KeyboardInterrupt) as exc:
        p.exit(1,"Remote smoke stopped: "+(str(exc) or type(exc).__name__)+"\n")

if __name__=="__main__":
    main()
