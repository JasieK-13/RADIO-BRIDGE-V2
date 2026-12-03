"""Tests for packet sync (issue #23): pin conflicts and presence persistence."""
import contextlib
import copy

from radio_bridge.net.manager import LinkManager, pinned_conflict

PIN_A = "aa" * 32
PIN_B = "bb" * 32


def peer(**overrides):
    row = {"id": "PR-1", "name": "peer", "fingerprint": PIN_A,
           "remote_id": "R1", "enabled": True}
    row.update(overrides)
    return row


def test_conflict_when_station_id_matches_but_pin_differs():
    rows = [peer()]
    assert pinned_conflict(rows, PIN_B, "R1", lambda p: False) is rows[0]


def test_no_conflict_when_pin_matches():
    rows = [peer()]
    assert pinned_conflict(rows, PIN_A, "R1", lambda p: False) is None


def test_no_conflict_for_a_different_station():
    rows = [peer()]
    assert pinned_conflict(rows, PIN_B, "R2", lambda p: False) is None


def test_no_conflict_for_unpinned_peer():
    rows = [peer(fingerprint=None)]
    assert pinned_conflict(rows, PIN_B, "R1", lambda p: False) is None


def test_no_conflict_for_disabled_peer():
    rows = [peer(enabled=False)]
    assert pinned_conflict(rows, PIN_B, "R1", lambda p: False) is None


def test_address_match_is_used_only_without_a_remote_id():
    rows = [peer(remote_id=None)]
    assert pinned_conflict(rows, PIN_B, "R1", lambda p: True) is rows[0]
    assert pinned_conflict(rows, PIN_B, "R1", lambda p: False) is None


class FakeStore:
    def __init__(self, peers):
        self.peers = peers

    def connect(self):
        return contextlib.nullcontext(None)

    def setting(self, db, key, default=None):
        return copy.deepcopy(self.peers) if key == "net_peers" else default

    def set_setting(self, db, key, value):
        if key == "net_peers":
            self.peers = copy.deepcopy(value)


class Stub:
    def __init__(self, peers):
        self.store = FakeStore(peers)
        self.peers = {row["id"]: copy.deepcopy(row) for row in peers}


def test_presence_fields_persist_and_update_memory():
    stub = Stub([{"id": "PR-1", "name": "peer"}])
    LinkManager._persist_peer_fields(stub, "PR-1", since="2026-12-03T10:00:00+00:00")
    assert stub.store.peers[0]["since"] == "2026-12-03T10:00:00+00:00"
    assert stub.peers["PR-1"]["since"] == "2026-12-03T10:00:00+00:00"

    LinkManager._persist_peer_fields(
        stub, "PR-1", last_seen_at="2026-12-03T10:30:00+00:00", since=None)
    assert stub.store.peers[0]["last_seen_at"] == "2026-12-03T10:30:00+00:00"
    assert stub.store.peers[0]["since"] is None

def test_presence_rows_carry_link_and_hops():
    from radio_bridge.net.manager import LinkManager
    class Stub:
        def __init__(self):
            self.peers = {"PR-1": {"id": "PR-1", "verified": True}}
            self.links = {"PR-1": object()}
            self.peer_runtime = {}
            self._udp_state = {}
            self._shared = {}
            self._via = {}
            self._cache_lock = __import__("threading").Lock()
            self._status_cache = {}
            self._listening = True
            self._port = 8766
            self._bind = "127.0.0.1"
            self.identity = (None, "f" * 64)
    stub = Stub()
    stub._expire_shared = lambda: None
    stub._via_view = lambda: []
    LinkManager._refresh(stub)
    row = stub._status_cache["peers"][0]
    assert row["link"] == "direct" and row["hops"] == 0
    assert row["share_peers"] is False


def test_peer_list_requires_verified_and_opt_in():
    from radio_bridge.net.manager import LinkManager
    class Stub:
        def __init__(self, peers):
            self.peers = peers
    stub = Stub({"PR-1": {"verified": False, "share_peers": True},
                 "PR-2": {"verified": True, "share_peers": False},
                 "PR-3": {"verified": True, "share_peers": True}})
    assert LinkManager._peer_allows_share_peers(stub, "PR-1") is False
    assert LinkManager._peer_allows_share_peers(stub, "PR-2") is False
    assert LinkManager._peer_allows_share_peers(stub, "PR-3") is True
