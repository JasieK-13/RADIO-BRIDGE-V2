"""Deterministic software audio detection for the manually armed gateway."""
from dataclasses import dataclass
from math import isfinite, log10
from typing import Protocol

from .resample import samples_le


class SignalDetector(Protocol):
    """Returns a signal level for a fresh frame. The default is audio dBFS."""
    def __call__(self, frame) -> float: ...


def audio_dbfs(frame):
    samples = samples_le(frame.data)
    energy = sum(value * value for value in samples) / len(samples)
    return 10 * log10(energy / (32768 ** 2)) if energy else -120.0


@dataclass(frozen=True)
class GateSettings:
    threshold_dbfs: float = -42
    hysteresis_db: float = 4
    activation_ms: int = 120
    hang_ms: int = 450
    maximum_seconds: int = 30

    @classmethod
    def parse(cls, raw):
        if not isinstance(raw, dict) or any(key not in cls.__dataclass_fields__ for key in raw):
            raise ValueError("Invalid gateway detection settings")
        result = cls(**raw)
        for value, low, high in ((result.threshold_dbfs, -85, -3), (result.hysteresis_db, 1, 24)):
            if type(value) not in (int, float) or not isfinite(value) or not low <= value <= high:
                raise ValueError("Gateway threshold or hysteresis is out of range")
        for value, low, high in ((result.activation_ms, 20, 2000), (result.hang_ms, 80, 5000),
                                 (result.maximum_seconds, 1, 45)):
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Gateway activation, hang or maximum duration is out of range")
        return result


class Squelch:
    def __init__(self, settings, detect: SignalDetector = audio_dbfs):
        self.settings, self.detect = settings, detect
        self.candidate = self.last_audio = self.last_frame = None
        self.open = self.wait_for_quiet = False

    def feed(self, frame):
        stamp = frame.captured_at
        cfg = self.settings
        if self.last_frame is not None:
            if stamp <= self.last_frame:
                return False
            if stamp - self.last_frame > .1:
                self.candidate = None
        self.last_frame = stamp
        value = self.detect(frame)
        if self.wait_for_quiet:
            if value < cfg.threshold_dbfs - cfg.hysteresis_db:
                if self.candidate is None:
                    self.candidate = stamp
                if stamp - self.candidate >= cfg.hang_ms / 1000:
                    self.wait_for_quiet = False
                    self.candidate = None
            else:
                self.candidate = None
            return False
        if self.open:
            if value >= cfg.threshold_dbfs - cfg.hysteresis_db:
                self.last_audio = stamp
            return self.open
        if value < cfg.threshold_dbfs:
            self.candidate = None
            return False
        if self.candidate is None:
            self.candidate = stamp
        if stamp - self.candidate >= cfg.activation_ms / 1000:
            self.open = True
            self.last_audio = stamp
        return self.open

    def expire(self, now):
        if self.open and now - self.last_audio >= self.settings.hang_ms / 1000:
            self.open, self.candidate = False, None
            return True
        return False

    def require_quiet(self):
        self.open, self.candidate, self.wait_for_quiet = False, None, True
