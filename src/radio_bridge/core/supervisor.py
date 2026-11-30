"""Explicitly started child process lifecycle; no shell or RF control."""
import subprocess
from pathlib import Path
from threading import RLock

class ProcessSupervisor:
    def __init__(self):
        self._process = None
        self._lock = RLock()

    def start(self, executable: Path, args=()):
        with self._lock:
            if self._process is not None and self._process.poll() is None:
                raise RuntimeError("Process already running")
            if not executable.is_absolute() or not executable.is_file():
                raise ValueError("An explicit absolute executable path is required")
            self._process = subprocess.Popen([str(executable), *args], shell=False,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def status(self):
        with self._lock:
            if self._process is None:
                return {"state": "stopped", "returncode": None}
            code = self._process.poll()
            return {"state": "running" if code is None else "exited", "returncode": code}

    def stop(self, timeout=2.0):
        with self._lock:
            p = self._process
            if p is None:
                return
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait(timeout=timeout)
            self._process = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()
