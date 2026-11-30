# Running the V0.1.0 foundation

Status: source implementation committed; validation pending. No hardware, network peers, RF TX, real map, or actual message transmission.

## Windows
Install Python 3.11+ (3.12 recommended) and Git if absent. Obtain the private repository's develop branch from GitHub (signed in).
Run setup.bat, then start.bat. The launcher opens http://127.0.0.1:8765/ once startup succeeds. Stop from the launcher console using Ctrl+C. Closing the browser does not stop the server. If port 8765 is occupied: start.bat --port 8766.

## Linux
From the repository, use sh setup.sh and sh start.sh. Python venv support may need the distribution's python3-venv package. No root access required for app setup. Use sh start.sh --port 8766 if needed.

## Validation
1. Load the dashboard. Confirm footer says backend connected, RF disabled.
2. In Settings rename the station; reload and restart. Name and station ID must persist.
3. Test RX and reset; simulate fault, verify RF disabled and receiver cannot start until reset.
4. Generate synthetic SMS and GPS in Tools. Open Messages, save a test draft. Check that nothing is delivered.
5. Filter events. Restart: settings, recent synthetic history and test drafts should remain, receiver should be idle.
6. Stop the backend while dashboard open. Footer should indicate disconnection. Restart and confirm reconnect.
7. Run tests: Windows .venv\Scripts\python.exe -m pytest; Linux .venv/bin/python -m pytest.
8. Check 1366x768, 1920x1080, and mobile viewport. Map remains schematic.

Data is stored under %LOCALAPPDATA%\RadioBridgeV2 on Windows, $XDG_DATA_HOME/radio-bridge-v2 or ~/.local/share/radio-bridge-v2 on Linux. Override with RADIO_BRIDGE_DATA_DIR for a separate test instance. Use one process per data directory. SQLite retains up to 100 synthetic records per category. Never store real radio identifiers or real locations in this simulation. Logs rotate locally.

Opening index.html directly from disk still gives a temporary standalone preview. Running the old python -m http.server instruction does not provide the backend; use the launcher instead. HTTP API is localhost-only with Host and Origin checks and a required action header; it is not a remote access/authentication solution. No public port forwarding.

## Actual implemented API
GET /api/v1/status and POST /api/v1/actions {action,payload}. Browser polls once per second and reconnects when local server returns. WebSockets and remote authentication deferred. The UI/provider contract remains unchanged. No live mode available.
