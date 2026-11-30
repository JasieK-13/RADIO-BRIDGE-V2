"""Address classification for the LAN binding milestone (CR-20261130-lan-binding).

Loopback and private LAN addresses are allowed; public/WAN addresses stay
refused until the WAN security review. Pure stdlib so both the CLI and the
state layer can share it.
"""
import ipaddress

_PRIVATE_V4 = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)
_PRIVATE_V6 = (
    ipaddress.ip_network("fc00::/7"),   # unique local
    ipaddress.ip_network("fe80::/10"),  # link-local
)

BIND_MESSAGE = ("Bind address must be 127.0.0.1, a private LAN address, or 0.0.0.0 "
                "for an explicit LAN trial; public addresses need the WAN security review.")
PEER_MESSAGE = ("Peer host must be localhost, a loopback address, or a private LAN "
                "address (10/8, 172.16/12, 192.168/16); public/WAN peers need the "
                "WAN security review.")


def is_lan_address(address):
    """True for loopback and private/link-local addresses (never public)."""
    if address.version == 4:
        return address.is_loopback or any(address in net for net in _PRIVATE_V4)
    return (address.is_loopback or address.is_link_local
            or any(address in net for net in _PRIVATE_V6))


def validate_bind_address(value):
    """Normalise a listener bind address; raises ValueError for public hosts."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Bind address is required.")
    value = value.strip()
    if value == "0.0.0.0":
        return value  # all interfaces, explicitly requested LAN trial only
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        raise ValueError(BIND_MESSAGE) from None
    if not is_lan_address(address):
        raise ValueError(BIND_MESSAGE)
    return value
