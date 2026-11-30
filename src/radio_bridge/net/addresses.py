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
    # Private overlay range (Tailscale). CR-20261130-overlay-addresses.
    ipaddress.ip_network("100.64.0.0/10"),
)
_PRIVATE_V6 = (
    ipaddress.ip_network("fc00::/7"),   # unique local
    ipaddress.ip_network("fe80::/10"),  # link-local
)

BIND_MESSAGE = ("Bind address must be 127.0.0.1, a private LAN address, a private "
                "overlay address (e.g. Tailscale 100.64/10), or 0.0.0.0 for an "
                "explicit trial; public addresses need the WAN security review.")
PEER_MESSAGE = ("Peer host must be localhost, a loopback/private LAN address, or a "
                "private overlay address (Tailscale 100.64/10).")
PUBLIC_PEER_MESSAGE = ("Public/WAN peer hosts are refused unless the app is started "
                       "with --wan-direct (map this side) or --allow-public-peers "
                       "(dial out to public peers only).")


def is_lan_address(address):
    """True for loopback, private/link-local and private-overlay addresses."""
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
