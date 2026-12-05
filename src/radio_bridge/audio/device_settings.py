"""Discover and resolve explicit station audio preferences via PortAudio."""
from dataclasses import asdict, dataclass
from sys import platform

from .sounddevice_io import AudioDeviceError, DeviceFormat, DEVICE_RATES


def logical_endpoints(formats, saved=None, system=platform):
    priorities = (("wasapi", "directsound", "mme") if system == "win32" else
                  ("core audio",) if system == "darwin" else ("pipewire", "pulseaudio", "alsa", "jack"))
    groups = {}
    for fmt in formats:
        # Opaque identifiers are provider scoped. With no ID, only exact names
        # from the ambiguity-filtered inventory may share a logical entry.
        key = (fmt["backend"], fmt["identifier"]) if fmt.get("identifier") else ("", fmt["name"])
        groups.setdefault(key, []).append(fmt)

    def rank(fmt):
        backend = fmt["backend"].lower()
        order = next((i for i, native in enumerate(priorities) if native in backend), len(priorities))
        preferred = bool(saved and all(fmt.get(field) == saved.get(field) for field in
                        ("backend", "identifier", "rate", "channels")) and
                        (fmt.get("identifier") or fmt["name"] == saved.get("name")))
        return (not preferred, order, fmt["rate"] != (fmt.get("default_rate") or 48000), -fmt["channels"])

    return [{"name": variants[0]["name"], "recommended": min(variants, key=rank),
             "formats": sorted(variants, key=rank)} for variants in groups.values()]


@dataclass(frozen=True)
class DeviceSelection:
    backend: str
    name: str
    rate: int
    channels: int
    identifier: str | None = None
    latency: str = "default"

    @classmethod
    def parse(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Select an audio device and format")
        backend, name = data.get("backend"), data.get("name")
        identifier = data.get("identifier")
        if not all(isinstance(v, str) and 0 < len(v) <= 512 for v in (backend, name)):
            raise ValueError("An exact audio backend and device name are required")
        if identifier is not None and (not isinstance(identifier, str) or not 0 < len(identifier) <= 512):
            raise ValueError("Invalid device identifier")
        rate, channels = data.get("rate"), data.get("channels")
        DeviceFormat(0, rate, channels)
        latency = data.get("latency", "default")
        if latency not in ("default", "low"):
            raise ValueError("Choose driver default or low latency")
        return cls(backend, name, rate, channels, identifier, latency)


class DeviceCatalog:
    """Indexes are valid only for one enumeration. PortAudio has no portable ID."""

    def __init__(self, backend=None):
        if backend is None:
            try:
                import sounddevice as backend
            except (ImportError, OSError) as exc:
                raise AudioDeviceError("Optional sounddevice/PortAudio backend is unavailable") from exc
        self.backend = backend

    def _devices(self, direction):
        try:
            hosts = self.backend.query_hostapis()
            devices = self.backend.query_devices()
        except self.backend.PortAudioError as exc:
            raise AudioDeviceError("Audio device enumeration failed") from exc
        for index, device in enumerate(devices):
            if device[f"max_{direction}_channels"]:
                yield index, hosts[device["hostapi"]]["name"], device

    def _check(self, fmt, direction):
        getattr(self.backend, f"check_{direction}_settings")(**fmt.parameters())

    def discover(self, direction, *, include_defaults=False):
        rows = []
        devices = list(self._devices(direction))
        for index, host, device in devices:
            formats = []
            for rate in DEVICE_RATES:
                for channels in range(1, min(2, device[f"max_{direction}_channels"]) + 1):
                    try:
                        self._check(DeviceFormat(index, rate, channels), direction)
                    except (ValueError, self.backend.PortAudioError):
                        continue
                    selection = DeviceSelection(host, device["name"], rate, channels, device.get("identifier"))
                    row = asdict(selection)
                    if include_defaults:
                        row["default_rate"] = device.get("default_samplerate")
                    formats.append(row)
            rows.extend(formats)
        # An ambiguous pair is unusable even when its formats happen to differ.
        return [row for row in rows if len(self._matches(DeviceSelection.parse(row), devices)) == 1]

    @staticmethod
    def _matches(selection, devices):
        return [index for index, host, device in devices
                if selection.backend == host and (
                    selection.identifier == device.get("identifier") if selection.identifier is not None
                    else selection.name == device["name"])]

    def resolve(self, selection, direction):
        matches = self._matches(selection, self._devices(direction))
        if len(matches) != 1:
            raise AudioDeviceError(f"Saved {direction} device is missing or ambiguous. Refresh and choose it again.")
        fmt = DeviceFormat(matches[0], selection.rate, selection.channels)
        try:
            self._check(fmt, direction)
        except (ValueError, self.backend.PortAudioError) as exc:
            raise AudioDeviceError(f"Saved {direction} format is unavailable. Refresh and choose a compatible format. Backend: {exc}") from exc
        return fmt
