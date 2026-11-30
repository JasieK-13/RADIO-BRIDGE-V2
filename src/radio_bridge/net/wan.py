"""WAN integration points — deliberately inert.

CR-20261130-wan-scaffold: every WAN capability stays disabled until the WAN
security/technical review (docs/NETWORKING-PLAN.md §17) and a separate change
record. This module only describes the planned surface so the snapshot, the UI
and any future implementation share one source of truth. Nothing here opens a
socket, resolves a name, touches a router or carries media.
"""
from copy import deepcopy

WAN_FEATURES = (
    {"id": "public_bind", "label": "Public listener address",
     "status": "blocked", "reason": "WAN security review required"},
    {"id": "nat_traversal", "label": "NAT traversal (UPnP / NAT-PMP / PCP / ICE)",
     "status": "planned", "reason": "vetted-library evaluation pending"},
    {"id": "discovery", "label": "Advertising / rendezvous server",
     "status": "planned", "reason": "consent + security review pending"},
    {"id": "relay", "label": "Relay carry (opt-in, one hop)",
     "status": "planned", "reason": "double consent + trust boundary review pending"},
    {"id": "data_saver", "label": "Data-saver / mobile profiles",
     "status": "planned", "reason": "limits model pending NET-2 media"},
    {"id": "ip_family", "label": "IPv4 / IPv6 selection",
     "status": "planned", "reason": "family-preference design pending WAN review"},
)


def summary():
    """Machine-readable WAN state: disabled everywhere, no active code path."""
    return {
        "enabled": False,
        "status": "disabled — pending WAN security review",
        "features": [deepcopy(feature) for feature in WAN_FEATURES],
    }
