"""Manual two-second native speaker or cable check. No network or disk recording."""
import argparse
from dataclasses import replace
from itertools import islice
from time import monotonic

from radio_bridge.audio.endpoints import ToneSource
from radio_bridge.audio.sounddevice_io import AudioDeviceError, DeviceFormat, sounddevice_endpoints


def capture(source, clock=monotonic):
    frames = source.open("cable-check", clock)
    try:
        return tuple(islice(frames, 100))
    finally:
        frames.close()


def play(sink, frames):
    sink.start("speaker-check")
    try:
        for frame in frames:
            sink.write(replace(frame, session="speaker-check"))
    finally:
        sink.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("list", "tone", "cable"))
    parser.add_argument("--input", type=int, help="CABLE Output recording device index")
    parser.add_argument("--output", type=int, help="Physical speaker or headphone device index")
    parser.add_argument("--input-channels", type=int, choices=(1, 2), default=2)
    parser.add_argument("--output-channels", type=int, choices=(1, 2), default=2)
    args = parser.parse_args()
    try:
        import sounddevice
    except (ImportError, OSError):
        parser.error("Install the optional sounddevice backend in the bench environment")
    if args.mode == "list":
        print(sounddevice.query_devices())
        return
    if args.input is None or args.output is None:
        parser.error("Supply the explicit CABLE Output and physical speaker indices")
    try:
        source, sink = sounddevice_endpoints(
            DeviceFormat(args.input, 16000, args.input_channels),
            DeviceFormat(args.output, 16000, args.output_channels), backend=sounddevice)
        for kind, index in (("input", args.input), ("output", args.output)):
            print(f"{kind}: {sounddevice.query_devices(index, kind)['name']}")
        if input("Confirm physical speakers/headphones at low volume and TX disconnected [YES]: ") != "YES":
            print("No streams opened.")
            return
        if args.mode == "tone":
            frames = ToneSource(100).open("test-tone", monotonic)
        else:
            print("Capturing two seconds from the selected cable, then playing once.")
            frames = capture(source)
        play(sink, frames)
    except (ValueError, AudioDeviceError, sounddevice.PortAudioError) as exc:
        parser.exit(1, f"Device check stopped: {exc}\n")
    print("Device check complete. Confirm what you heard.")


if __name__ == "__main__":
    main()
