"""Local, explicitly started, time-limited live monitor. No RF, disk or network."""
import argparse
from collections import deque
import struct
from threading import Lock, Event
from time import monotonic
from .capture_bench import RATE, SAMPLES, mono
from .pcm import Frame

class MonitorQueue:
    """Timestamped local PCM queue. Drop oldest on overflow and discard stale audio."""
    def __init__(self, capacity=5, max_age=0.15, clock=monotonic):
        if type(capacity) is not int or not 1 <= capacity <= 10 or not 0 < max_age <= 0.2:
            raise ValueError("Invalid monitor queue bounds")
        self.capacity, self.max_age, self.clock = capacity, max_age, clock
        self.queue = deque()
        self.lock = Lock()
        self.counts = dict(captured=0, played=0, overflow=0, stale=0, silence=0,
                           input_status=0, output_status=0)

    def push(self, data):
        with self.lock:
            frame = Frame("local-monitor", self.counts["captured"], RATE, data)
            self.counts["captured"] += 1
            if len(self.queue) == self.capacity:
                self.queue.popleft()
                self.counts["overflow"] += 1
            self.queue.append((self.clock(), frame))

    def pop(self):
        with self.lock:
            now = self.clock()
            while self.queue and now - self.queue[0][0] >= self.max_age:
                self.queue.popleft()
                self.counts["stale"] += 1
            if not self.queue:
                self.counts["silence"] += 1
                return bytes(SAMPLES * 2)
            self.counts["played"] += 1
            return self.queue.popleft()[1].data

    def mark(self, key):
        with self.lock:
            self.counts[key] += 1

    def status(self):
        with self.lock:
            return {**self.counts, "queued": len(self.queue)}

    def clear(self):
        with self.lock:
            self.queue.clear()

def speaker_block(data, channels):
    if channels not in (1, 2) or len(data) != SAMPLES * 2:
        raise ValueError("Unexpected output block")
    return b"".join(struct.pack("<h", v // 4) * channels
                    for (v,) in struct.iter_unpack("<h", data))

def monitor(sd, input_id, output_id, seconds=30, *, confirmed=False, stop_event=None, report=None):
    if type(seconds) is not int or not 1 <= seconds <= 120:
        raise ValueError("Choose a duration of 1–120 seconds")
    if min(input_id, output_id) < 0 or input_id == output_id:
        raise ValueError("Choose distinct explicit devices")
    source = sd.query_devices(input_id)
    sink = sd.query_devices(output_id)
    if "cable output" not in source["name"].lower():
        raise ValueError("Select dedicated CABLE Output")
    if any(word in sink["name"].lower() for word in
           ("cable", "virtual", "voicemeeter", "loopback", "steam", "mapper", "spdif", "s/pdif")):
        raise ValueError("Select physical speakers or headphones")
    channels = min(2, source["max_input_channels"])
    out_channels = min(2, sink["max_output_channels"])
    if min(channels, out_channels) < 1:
        raise ValueError("Invalid device channel count")
    sd.check_input_settings(device=input_id, channels=channels, dtype="int16", samplerate=RATE)
    sd.check_output_settings(device=output_id, channels=out_channels, dtype="int16", samplerate=RATE)
    print("Input:", source["name"], "\nOutput:", sink["name"], flush=True)
    if not confirmed and input("Confirm public broadcast/authorized audio, physical speakers, TX disconnected. Type YES: ").strip() != "YES":
        return
    stop_event = stop_event if stop_event is not None else Event()
    report = report if report is not None else lambda status: print(status, flush=True)
    if stop_event.is_set():
        return
    q = MonitorQueue()
    failed = Event()
    errors = []
    def fail(exc):
        errors.append(str(exc))
        failed.set()

    def on_input(indata, frames, timing, status):
        try:
            if status:
                q.mark("input_status")
                q.clear()
                return
            if frames != SAMPLES:
                raise RuntimeError("Unexpected input block length")
            q.push(mono(bytes(indata), channels))
        except Exception as exc:
            fail(exc)
            raise sd.CallbackAbort

    def on_output(outdata, frames, timing, status):
        try:
            if frames != SAMPLES:
                raise RuntimeError("Unexpected output block length")
            if status:
                q.mark("output_status")
            outdata[:] = speaker_block(q.pop(), out_channels)
        except Exception as exc:
            outdata[:] = bytes(len(outdata))
            fail(exc)
            raise sd.CallbackAbort

    try:
        with sd.RawInputStream(device=input_id, samplerate=RATE, blocksize=SAMPLES,
                               channels=channels, dtype="int16", callback=on_input) as inp:
            with sd.RawOutputStream(device=output_id, samplerate=RATE, blocksize=SAMPLES,
                                    channels=out_channels, dtype="int16", callback=on_output) as out:
                print("Live monitor running. Ctrl+C to stop.", flush=True)
                start = monotonic()
                next_report = start
                while not stop_event.is_set() and monotonic() - start < seconds:
                    if failed.wait(min(0.1, max(0, seconds - (monotonic() - start)))):
                        raise RuntimeError(errors[0])
                    if not inp.active or not out.active:
                        raise RuntimeError("Audio stream stopped unexpectedly")
                    now = monotonic()
                    if now >= next_report:
                        report(q.status())
                        next_report = now + 1
    except KeyboardInterrupt:
        print("Stopped by user.")
    finally:
        q.clear()
    report(q.status())
    print("Final:", q.status(), flush=True)
    print("Monitor closed. No recording retained.")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=int, required=True)
    parser.add_argument("--output", type=int, required=True)
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    try:
        import sounddevice as sd
    except (ImportError, OSError) as exc:
        parser.error(str(exc))
    try:
        monitor(sd, args.input, args.output, args.seconds)
    except (ValueError, RuntimeError, sd.PortAudioError) as exc:
        parser.exit(1, "Monitor stopped: " + str(exc) + "\n")

if __name__ == "__main__":
    main()
