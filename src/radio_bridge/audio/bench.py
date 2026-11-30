"""Explicit local synthetic tone playback proof. No input devices or network."""
import argparse
import io
import math
import struct
import tempfile
import wave
from pathlib import Path
from .pcm import FrameBuffer, read_wav

def synthetic_wav():
    rate = 16000
    duration = 1
    samples = bytearray()
    for i in range(rate * duration):
        envelope = min(1.0, i / 320, (rate - 1 - i) / 320)
        samples.extend(struct.pack("<h", round(2500 * envelope * math.sin(2 * math.pi * 440 * i / rate))))
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "synthetic.wav"
        with wave.open(str(path), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            out.writeframes(samples)
        buffer = FrameBuffer()
        target = io.BytesIO()
        count = 0
        with wave.open(target, "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(rate)
            for frame in read_wav(path, "synthetic-bench"):
                if not buffer.push(frame):
                    raise RuntimeError("Unexpected duplicate frame")
                received = buffer.pop()
                out.writeframesraw(received.data)
                count += 1
        if count != 50 or buffer.status() != {"queued": 0, "dropped": 0}:
            raise RuntimeError("Unexpected bench frame count or buffer state")
        return target.getvalue(), count

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--play", action="store_true", help="Explicitly play the synthetic tone on Windows default audio output")
    args = parser.parse_args()
    data, count = synthetic_wav()
    print(f"PASS: {count} synthetic PCM frames reconstructed; no drops.")
    if args.play:
        try:
            import winsound
        except ImportError:
            parser.error("Playback bench requires Windows; dry-run is portable.")
        print("Playing one-second test tone on default Windows audio output.")
        winsound.PlaySound(data, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
        print("Playback call returned successfully; confirm tone was audible.")
    else:
        print("Dry run only; no audio device accessed.")

if __name__ == "__main__":
    main()
