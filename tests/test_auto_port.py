"""Control-port auto-detection: a busy port must not stop the station."""
import asyncio

from radio_bridge.net.manager import LinkManager


def test_control_port_falls_back_when_busy(tmp_path):
    async def scenario():
        blocker = await asyncio.start_server(lambda r, w: None, host="127.0.0.1", port=0)
        port = blocker.sockets[0].getsockname()[1]
        manager = LinkManager(tmp_path)
        with manager.store.connect() as db:
            manager.store.set_setting(db, "station_id", "TEST-STATION")
            manager.store.set_setting(db, "station_name", "TEST")
        await manager.start(port, bind="127.0.0.1", udp_path=False)
        actual = manager._port
        reported = manager.status()["port"]
        await manager.stop()
        blocker.close()
        await blocker.wait_closed()
        return port, actual, reported

    port, actual, reported = asyncio.run(scenario())
    assert actual != port, "expected the manager to move off a busy port"
    assert actual == port + 1
    assert reported == actual, "status must report the port actually bound"


def test_control_port_uses_requested_port_when_free(tmp_path):
    async def scenario():
        probe = await asyncio.start_server(lambda r, w: None, host="127.0.0.1", port=0)
        port = probe.sockets[0].getsockname()[1]
        probe.close()
        await probe.wait_closed()
        manager = LinkManager(tmp_path)
        with manager.store.connect() as db:
            manager.store.set_setting(db, "station_id", "TEST-STATION")
            manager.store.set_setting(db, "station_name", "TEST")
        await manager.start(port, bind="127.0.0.1", udp_path=False)
        actual = manager._port
        await manager.stop()
        return port, actual

    port, actual = asyncio.run(scenario())
    assert actual == port

def test_port_free_sees_a_wildcard_listener():
    import socket
    import threading
    from radio_bridge.net.manager import _port_free

    holder = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    holder.bind(("0.0.0.0", 0))
    holder.listen(5)
    port = holder.getsockname()[1]
    stop = {"value": False}

    def serve():
        holder.settimeout(0.3)
        while not stop["value"]:
            try:
                conn, _ = holder.accept()
                conn.close()
            except OSError:
                pass

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        assert _port_free("127.0.0.1", port) is False
        assert _port_free("0.0.0.0", port) is False
    finally:
        stop["value"] = True
        holder.close()

def test_port_free_reports_a_free_port():
    import socket
    from radio_bridge.net.manager import _port_free
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()
    assert _port_free("127.0.0.1", port) is True
