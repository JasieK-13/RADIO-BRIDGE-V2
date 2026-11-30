"""Read-only executable discovery; never launches or installs a decoder."""
import shutil
from dataclasses import dataclass

@dataclass(frozen=True)
class Candidate:
    name: str
    executables: tuple[str, ...]

CANDIDATES = (
    Candidate("DSD-neo", ("dsd-neo", "dsd-neo.exe")),
    Candidate("DSD-FME", ("dsd-fme", "dsd-fme.exe")),
    Candidate("DSD+", ("DSDPlus.exe", "dsdplus")),
    Candidate("RTL-SDR tools", ("rtl_test", "rtl_test.exe")),
    Candidate("GStreamer", ("gst-launch-1.0", "gst-launch-1.0.exe")),
)

def discover(search_path=None):
    results = []
    for candidate in CANDIDATES:
        path = next((p for exe in candidate.executables
                     if (p := shutil.which(exe, path=search_path))), None)
        results.append({"name": candidate.name, "found": path is not None,
                        "status": "Executable found; compatibility unverified" if path else "Not found on PATH"})
    return results
