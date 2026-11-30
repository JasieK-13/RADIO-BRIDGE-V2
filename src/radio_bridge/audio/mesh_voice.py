"""Synthetic remote voice smoke via an operator-configured MeshCentral TCP tunnel.

Both endpoints stay on IPv4 loopback. MeshCentral server and operators must
be trusted. This does not install or control MeshAgent or create a tunnel.
"""
import argparse
from .overlay_voice import receive, send, PORT

HOST = "127.0.0.1"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("role", choices=("send", "receive"))
    p.add_argument("--port", type=int, default=PORT)
    p.add_argument("--output", type=int)
    p.add_argument("--seconds", type=int, default=10)
    a = p.parse_args()
    if not 1024 <= a.port <= 65535:
        p.error("Invalid local port")
    if a.role == "receive" and a.output is None:
        p.error("Specify --output device ID")
    try:
        if a.role == "receive":
            import sounddevice as sd
            receive(sd, HOST, HOST, a.port, a.output,
                    transport_label="loopback (trusted MeshCentral tunnel)")
        else:
            send(HOST, HOST, a.port, a.seconds)
    except (Exception, KeyboardInterrupt) as exc:
        p.exit(1, "Mesh smoke stopped: " + (str(exc) or type(exc).__name__) + "\n")

if __name__ == "__main__":
    main()
