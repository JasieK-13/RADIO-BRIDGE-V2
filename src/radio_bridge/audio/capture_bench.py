"""Explicit, bounded local capture/playback bench; no RF or network."""
import argparse
import math
import struct
from .pcm import Frame, FrameBuffer

RATE = 48000
SAMPLES = RATE // 50

def mono(data, channels):
    if channels not in (1, 2) or len(data) != SAMPLES * channels * 2:
        raise ValueError("Unexpected PCM block size or channel count")
    if channels == 1:
        return bytes(data)
    return b"".join(struct.pack("<h", (left + right) // 2)
                    for left, right in struct.iter_unpack("<hh", data))

def capture(sd, device, seconds=5, channels=2):
    if type(seconds) is not int or not 1 <= seconds <= 5:
        raise ValueError("Bench duration must be 1–5 seconds")
    info = sd.query_devices(device)
    if "cable output" not in info["name"].lower():
        raise ValueError("Select the dedicated CABLE Output recording device")
    sd.check_input_settings(device=device, channels=channels, dtype="int16", samplerate=RATE)
    buffer = FrameBuffer()
    frames = []
    with sd.RawInputStream(device=device, channels=channels, dtype="int16",
                           samplerate=RATE, blocksize=SAMPLES) as stream:
        for seq in range(seconds * 50):
            data, overflow = stream.read(SAMPLES)
            if overflow:
                raise RuntimeError("Audio input overflow; bench stopped")
            buffer.push(Frame("local-capture", seq, RATE, mono(bytes(data), channels)))
            frames.append(buffer.pop().data)
    if buffer.status() != {"queued": 0, "dropped": 0}:
        raise RuntimeError("Unexpected buffer state")
    return b"".join(frames), len(frames)

def level(data):
    samples = [v for (v,) in struct.iter_unpack("<h", data)]
    rms = math.sqrt(sum(v*v for v in samples)/max(1,len(samples)))
    return 20*math.log10(max(rms,1e-9)/32768), max((abs(v) for v in samples), default=0)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List devices without opening streams")
    parser.add_argument("--input", type=int)
    parser.add_argument("--output", type=int)
    parser.add_argument("--channels", type=int, choices=(1,2), default=2)
    args = parser.parse_args()
    try:
        import sounddevice as sd
    except (ImportError, OSError) as exc:
        parser.error("Optional audio dependency unavailable: "+str(exc))
    if args.list:
        print(sd.query_devices())
        return
    if args.input is None or args.output is None or min(args.input,args.output)<0 or args.input==args.output:
        parser.error("Choose explicit distinct input and speaker/headphone output IDs")
    try:
        out = sd.query_devices(args.output)
        if any(word in out["name"].lower() for word in ("cable", "virtual", "voicemeeter", "loopback")):
            raise ValueError("Use physical speakers/headphones, not virtual routing")
        output_channels = min(2, out["max_output_channels"])
        if output_channels < 1:
            raise ValueError("Selected output has no playback channels")
        sd.check_output_settings(device=args.output, channels=output_channels,
                                 dtype="int16", samplerate=RATE)
        print("Input:",sd.query_devices(args.input)["name"], "\nOutput:",out["name"],flush=True)
        if input("Confirm public broadcast/authorized audio, physical speakers/headphones, TX disconnected. Type YES: ").strip()!="YES":
            return
        print("Capturing five seconds in memory; no file saved.", flush=True)
        data,count = capture(sd,args.input,channels=args.channels)
        rms,peak = level(data)
        print(f"Captured {count} PCM frames; RMS {rms:.1f} dBFS; peak {peak}/32768.")
        if peak == 0:
            print("Silent input; check SDR++ audio routing.")
            return
        print("Playing captured sample locally.",flush=True)
        with sd.RawOutputStream(device=args.output, channels=output_channels,
                                dtype="int16",samplerate=RATE,blocksize=SAMPLES) as stream:
            for i in range(0,len(data),SAMPLES*2):
                block=data[i:i+SAMPLES*2]
                # Reduce test playback amplitude to one quarter.
                block=b"".join(struct.pack("<h",v//4)*output_channels
                               for (v,) in struct.iter_unpack("<h",block))
                stream.write(block)
        print("Playback finished; confirm intelligible sound. No recording retained.")
    except (ValueError, RuntimeError, sd.PortAudioError) as exc:
        parser.exit(1, "Bench stopped: "+str(exc)+"\n")

if __name__ == "__main__":
    main()
