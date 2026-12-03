"""End-to-end sealing for relayed frames (CR-20261203-E2E-RELAY, issue #24).

Hybrid RSA-OAEP + AES-256-GCM. An envelope is addressed to a station id and
signed by the sender's station key; a relay forwards it without being able to
open it. The sender's certificate travels inside the envelope so a receiver
that already pins that station can check the fingerprint before trusting the
signature.
"""
import base64
import os
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .identity import (
    certificate_pem,
    fingerprint_of_der,
    load_certificate,
    sign_payload,
    verify_payload,
)

MAX_PLAINTEXT = 4096
NONCE_BYTES = 12


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _unb64(value: str) -> bytes:
    return base64.b64decode(value, validate=True)


def signed_fields(envelope: dict) -> bytes:
    """The bytes covered by the sender's signature (the ciphertext, not the cert)."""
    return "|".join(
        str(envelope.get(key, "")) for key in ("to", "from", "key", "nonce", "body")
    ).encode("ascii")


def seal(identity_path, recipient_cert_pem: str, to_id: str, from_id: str,
         payload: bytes) -> dict:
    """Encrypt ``payload`` for ``to_id`` and sign it as ``from_id``."""
    if not isinstance(payload, (bytes, bytearray)):
        raise TypeError("payload must be bytes")
    if len(payload) > MAX_PLAINTEXT:
        raise ValueError("payload exceeds %d bytes" % MAX_PLAINTEXT)
    recipient = load_certificate(recipient_cert_pem)
    aes_key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(NONCE_BYTES)
    body = AESGCM(aes_key).encrypt(nonce, bytes(payload), None)
    wrapped = recipient.public_key().encrypt(
        aes_key,
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(),
                     label=None),
    )
    envelope = {
        "type": "SEALED",
        "to": to_id,
        "from": from_id,
        "key": _b64(wrapped),
        "nonce": _b64(nonce),
        "body": _b64(body),
        "cert": certificate_pem(identity_path),
    }
    envelope["sig"] = sign_payload(identity_path, signed_fields(envelope))
    return envelope


def open_sealed(identity_path, envelope: dict, expected_fingerprint: str | None = None) -> bytes:
    """Verify and decrypt an envelope addressed to this station.

    ``expected_fingerprint`` is the pinned SHA-256 of the sender's certificate.
    When it is supplied, a different certificate in the envelope is refused
    before the signature is even checked.
    """
    if envelope.get("type") != "SEALED":
        raise ValueError("not a sealed envelope")
    cert_pem = envelope.get("cert")
    if not cert_pem:
        raise ValueError("sealed envelope has no signer certificate")
    cert = load_certificate(cert_pem)
    fingerprint = fingerprint_of_der(cert.public_bytes(serialization.Encoding.DER))
    if expected_fingerprint and fingerprint != expected_fingerprint:
        raise ValueError("sealed signer does not match the pinned fingerprint")
    if not verify_payload(cert, signed_fields(envelope), str(envelope.get("sig", ""))):
        raise ValueError("sealed signature is invalid")
    key = serialization.load_pem_private_key(Path(identity_path).read_bytes(), password=None)
    aes_key = key.decrypt(
        _unb64(envelope["key"]),
        padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(),
                     label=None),
    )
    return AESGCM(aes_key).decrypt(_unb64(envelope["nonce"]), _unb64(envelope["body"]), None)
