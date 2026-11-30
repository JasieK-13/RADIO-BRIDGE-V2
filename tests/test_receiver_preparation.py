import sys
import time
from pathlib import Path
import pytest
from radio_bridge.core.supervisor import ProcessSupervisor
from radio_bridge.decoders.discovery import discover

def test_discovery_no_execution(monkeypatch):
    calls = []
    def fake_which(name, path=None):
        calls.append((name, path))
        return '/fake/dsd-neo' if name == 'dsd-neo' else None
    monkeypatch.setattr('radio_bridge.decoders.discovery.shutil.which', fake_which)
    results = discover('test-path')
    assert results[0]['found'] is True
    assert all(not item['found'] for item in results[1:])
    assert all(path == 'test-path' for _, path in calls)
    assert 'unverified' in results[0]['status']

def test_supervisor_start_stop():
    with ProcessSupervisor() as supervisor:
        supervisor.start(Path(sys.executable), ['-c', 'import time; time.sleep(30)'])
        assert supervisor.status()['state'] == 'running'
        with pytest.raises(RuntimeError):
            supervisor.start(Path(sys.executable))
    assert supervisor.status()['state'] == 'stopped'

def test_supervisor_detects_exit():
    with ProcessSupervisor() as supervisor:
        supervisor.start(Path(sys.executable), ['-c', 'raise SystemExit(7)'])
        deadline = time.monotonic() + 5
        while supervisor.status()['state'] == 'running' and time.monotonic() < deadline:
            time.sleep(0.02)
        assert supervisor.status() == {'state': 'exited', 'returncode': 7}

def test_supervisor_rejects_relative_path():
    with ProcessSupervisor() as supervisor:
        with pytest.raises(ValueError):
            supervisor.start(Path('decoder'))
