"""Tests for end-to-end sealing (issue #24)."""
import pytest

from radio_bridge.net.identity import certificate_pem, load_or_create
from radio_bridge.net.sealing import open_sealed, seal


@pytest.fixture()
def identities(tmp_path):
    a_dir = tmp_path / "a"
    b_dir = tmp_path / "b"
    c_dir = tmp_path / "c"
    a_key, a_fp = load_or_create(a_dir, "STATION-A")
    b_key, b_fp = load_or_create(b_dir, "STATION-B")
    c_key, c_fp = load_or_create(c_dir, "STATION-C")
    return {
        "a": (a_key, a_fp), "b": (b_key, b_fp), "c": (c_key, c_fp),
    }


def test_round_trip_to_destination(identities):
    (a_key, a_fp), (b_key, b_fp) = identities["a"], identities["b"]
    envelope = seal(a_key, certificate_pem(b_key), "STATION-B", "STATION-A", b"hello")
    assert envelope["type"] == "SEALED"
    assert envelope["to"] == "STATION-B"
    assert open_sealed(b_key, envelope, a_fp) == b"hello"


def test_relay_cannot_open(identities):
    (a_key, a_fp), (b_key, _), (c_key, _) = identities["a"], identities["b"], identities["c"]
    envelope = seal(a_key, certificate_pem(b_key), "STATION-B", "STATION-A", b"secret")
    with pytest.raises(Exception):
        open_sealed(c_key, envelope, a_fp)


def test_wrong_pinned_sender_is_refused(identities):
    (a_key, _), (b_key, _), (_, c_fp) = identities["a"], identities["b"], identities["c"]
    envelope = seal(a_key, certificate_pem(b_key), "STATION-B", "STATION-A", b"hello")
    with pytest.raises(ValueError, match="pinned fingerprint"):
        open_sealed(b_key, envelope, c_fp)


def test_tampered_body_fails_signature(identities):
    (a_key, a_fp), (b_key, _) = identities["a"], identities["b"]
    envelope = seal(a_key, certificate_pem(b_key), "STATION-B", "STATION-A", b"hello")
    envelope["body"] = envelope["body"][:-4] + "AAAA"
    with pytest.raises(ValueError):
        open_sealed(b_key, envelope, a_fp)


def test_oversized_payload_is_refused(identities):
    (a_key, _), (b_key, _) = identities["a"], identities["b"]
    with pytest.raises(ValueError, match="exceeds"):
        seal(a_key, certificate_pem(b_key), "STATION-B", "STATION-A", b"x" * 5000)
