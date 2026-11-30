"""Per-instance TLS identity: runtime-generated key pair + self-signed certificate.

The private key exists only in the local data directory (gitignored). The
SHA-256 fingerprint of the DER-encoded certificate is the public trust anchor
operators exchange when adding peers (SSH-style TOFU).

Server identity is proven by the pinned TLS certificate. Client identity is
proven by an SSH-style challenge-response signature over a server nonce
(see protocol.auth_payload): stdlib ssl cannot verify self-signed client
certificates against an empty trust store, and TOFU makes a shared CA
impossible, so the signature is the vetted alternative.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.x509.oid import NameOID

IDENTITY_FILE = "net_identity.pem"
KEY_SIZE = 2048
VALID_DAYS = 3650


def fingerprint_of_der(der: bytes) -> str:
    """SHA-256 of the DER certificate, hex-encoded — the peer pin value."""
    return sha256(der).hexdigest()


def load_or_create(directory, station_id):
    """Return ``(pem_path, fingerprint_hex)``; generated once per instance."""
    path = Path(directory) / IDENTITY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        cert = x509.load_pem_x509_certificate(path.read_bytes())
        return path, fingerprint_of_der(cert.public_bytes(serialization.Encoding.DER))
    key = rsa.generate_private_key(public_exponent=65537, key_size=KEY_SIZE)
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, station_id)])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=VALID_DAYS))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
        .sign(key, hashes.SHA256())
    )
    pem = (
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
        + cert.public_bytes(serialization.Encoding.PEM)
    )
    path.write_bytes(pem)
    return path, fingerprint_of_der(cert.public_bytes(serialization.Encoding.DER))


def certificate_pem(pem_path) -> str:
    """The certificate-only PEM (never the private key) for HELLO exchange."""
    cert = x509.load_pem_x509_certificate(Path(pem_path).read_bytes())
    return cert.public_bytes(serialization.Encoding.PEM).decode("ascii")


def load_certificate(cert_pem: str):
    return x509.load_pem_x509_certificate(cert_pem.encode("ascii"))


def sign_payload(pem_path, payload: bytes) -> str:
    key = serialization.load_pem_private_key(Path(pem_path).read_bytes(), password=None)
    signature = key.sign(
        payload,
        padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
        hashes.SHA256(),
    )
    return signature.hex()


def verify_payload(cert, payload: bytes, signature_hex: str) -> bool:
    try:
        signature = bytes.fromhex(signature_hex)
        cert.public_key().verify(
            signature,
            payload,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
            hashes.SHA256(),
        )
        return True
    except (InvalidSignature, ValueError):
        return False

