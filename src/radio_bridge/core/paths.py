import os
import sys
from pathlib import Path

def data_dir() -> Path:
    override = os.environ.get("RADIO_BRIDGE_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "RadioBridgeV2"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "radio-bridge-v2"
