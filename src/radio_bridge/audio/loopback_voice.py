"""Temporary two-process PCM smoke test. Loopback ONLY, not the peer protocol."""
import argparse
import hmac
import math
import secrets
import socket
import struct
import time
from .capture_bench import RATE, SAMPLES, mono
from .monitor import speaker_block
from .pcm import Frame

HOST = "127.0.0.1"
PORT = 18765
HEADER = struct.Struct("!Qd")
BLOCK = SAMPLES * 2
MAX_AGE = .15
MAX_FRAMES = 1500

def receive_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            if not data:
                return None
            raise ValueError("Truncated smoke frame")
        data.extend(chunk)
    return bytes(data)

def packet(sequence, data, clock=time.monotonic):
    frame = Frame("loopback-smoke", sequence, RATE, data)
    return HEADER.pack(frame.sequence, clock()) + frame.data

def unpack(data, last, clock=time.monotonic):
    if len(data) != HEADER.size + BLOCK:
        raise ValueError("Wrong frame length")
    seq, stamp = HEADER.unpack_from(data)
    now = clock()
    if seq != last + 1 or seq >= MAX_FRAMES or not math.isfinite(stamp) or stamp > now + .01:
        raise ValueError("Invalid smoke sequence or timestamp")
    frame = Frame("loopback-smoke", seq, RATE, data[HEADER.size:])
    return frame, now - stamp >= MAX_AGE

def tone(seq):
    return b"".join(struct.pack("<h", round(2000 * math.sin(2*math.pi*440*(seq*SAMPLES+i)/RATE))
                                if seq % 50 < 20 else 0) for i in range(SAMPLES))

def tune_socket(sock):
    sock.settimeout(2)
    sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

def listen(sd, output, port):
    info = sd.query_devices(output)
    if output < 0 or any(word in info["name"].lower() for word in
        ("cable", "virtual", "steam", "mapper", "voicemeeter", "loopback", "spdif", "s/pdif")):
        raise ValueError("Select physical speakers/headphones")
    channels = min(2, info["max_output_channels"])
    if channels < 1:
        raise ValueError("Not an output device")
    sd.check_output_settings(device=output, channels=channels, dtype="int16", samplerate=RATE)
    token = secrets.token_hex(16)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.bind((HOST, port))
        server.listen(1)
        server.settimeout(180)
        print("Station 2 listening on localhost only. One-time code:", token, flush=True)
        print("Start Station 1 in a second CMD within 180 seconds.", flush=True)
        try:
            conn, _ = server.accept()
        except socket.timeout as exc:
            raise RuntimeError("No sender connected within three minutes. Restart Station 2.") from exc
        with conn:
            tune_socket(conn)
            received = receive_exact(conn, 32)
            if received is None or not hmac.compare_digest(received, token.encode("ascii")):
                raise ValueError("Invalid local smoke code")
            with sd.RawOutputStream(device=output, channels=channels, dtype="int16",
                                    samplerate=RATE, blocksize=SAMPLES) as out:
                conn.sendall(b"OK")
                last = -1
                played = stale = underflow = 0
                end = time.monotonic() + 35
                while time.monotonic() < end and last + 1 < MAX_FRAMES:
                    data = receive_exact(conn, HEADER.size + BLOCK)
                    if data is None:
                        break
                    frame, expired = unpack(data, last)
                    last = frame.sequence
                    if expired:
                        stale += 1
                        continue
                    if out.write(speaker_block(frame.data, channels)):
                        underflow += 1
                    played += 1
                print(f"Station 2: received={last+1}, played={played}, stale={stale}, output_underflow={underflow}", flush=True)

def prompt_code():
    # Visible entry for this temporary localhost-only code, not a password.
    for _ in range(3):
        code = input("Paste Station 2 code (32 hex characters), then Enter: ").strip().lower()
        if len(code) == 32 and all(c in "0123456789abcdef" for c in code):
            return code
        print(f"Invalid code: received {len(code)} characters; copy only the 32-character code.", flush=True)
    raise ValueError("Three invalid code entries. Restart sender and copy the current receiver code.")

def send(sd, source, device, port, seconds):
    if not 1 <= seconds <= 30:
        raise ValueError("Duration must be 1–30 seconds")
    channels = 0
    if source == "cable":
        if device is None or device < 0:
            raise ValueError("Select an explicit cable input")
        info = sd.query_devices(device)
        if "cable output" not in info["name"].lower():
            raise ValueError("Select dedicated CABLE Output")
        channels = min(2, info["max_input_channels"])
        if channels < 1:
            raise ValueError("No input channels")
        sd.check_input_settings(device=device, channels=channels, dtype="int16", samplerate=RATE)
        if input("Confirm authorized audio only, all output transmitters disconnected. Type YES: ").strip() != "YES":
            return
    code = prompt_code()
    with socket.create_connection((HOST, port), timeout=2) as conn:
        tune_socket(conn)
        conn.sendall(code.encode("ascii"))
        if receive_exact(conn, 2) != b"OK":
            raise ValueError("Station 2 did not accept session")
        if source == "tone":
            start = time.monotonic()
            for seq in range(seconds * 50):
                delay = start + seq * .02 - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                conn.sendall(packet(seq, tone(seq)))
        else:
            with sd.RawInputStream(device=device, channels=channels, dtype="int16",
                                   samplerate=RATE, blocksize=SAMPLES) as inp:
                for seq in range(seconds * 50):
                    data, overflow = inp.read(SAMPLES)
                    if overflow:
                        raise RuntimeError("Input overflow; smoke stopped")
                    conn.sendall(packet(seq, mono(bytes(data), channels)))
        conn.shutdown(socket.SHUT_WR)
        print(f"Station 1: sent {seconds*50} frames.", flush=True)

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=("send","receive"))
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--output", type=int)
    p.add_argument("--input", type=int)
    p.add_argument("--source", choices=("tone","cable"), default="tone")
    p.add_argument("--seconds", type=int, default=10)
    a = p.parse_args()
    if not 1024 <= a.port <= 65535:
        p.error("Invalid local port")
    try:
        import sounddevice as sd
        if a.role == "receive":
            if a.output is None:
                p.error("Select explicit physical output")
            listen(sd, a.output, a.port)
        else:
            send(sd, a.source, a.input, a.port, a.seconds)
    except (ValueError, RuntimeError, OSError, ImportError, KeyboardInterrupt, EOFError) as exc:
        p.exit(1, "Smoke stopped: " + (str(exc) or type(exc).__name__) + "\n")

if __name__ == "__main__":
    main()
