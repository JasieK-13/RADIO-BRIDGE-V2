"""WAN direct mode: UPnP IGD TCP port mapping (opt-in).

CR-20261130-wan-direct-upnp. The operator must explicitly enable this; the
default remains LAN/overlay only. Only the peer control port is mapped, with a
one-hour lease, renewed periodically and removed on shutdown.

Uses the vetted `upnpclient` library (SSDP + SOAP); no hand-rolled NAT code.
If no UPnP gateway exists (common: UPnP disabled, or CGNAT), the status reports
why and nothing is exposed.
"""
import asyncio
import logging
import socket

log = logging.getLogger("radio_bridge.net")

LEASE_SECONDS = 3600
RENEW_SECONDS = 1500
DESCRIPTION = "Radio Bridge V2 peer control"

DISABLED_STATUS = {"enabled": False, "mapped": False, "external_ip": None,
                   "port": None, "gateway": None, "error": None}
STUN_DISABLED = {"enabled": False, "external_ip": None, "external_port": None,
                 "nat_type": None, "server": None, "error": None}
STUN_DEFAULT_HOST = "stun.l.google.com"
STUN_DEFAULT_PORT = 19302


def _upnp():
    try:
        import upnpclient
        return upnpclient
    except Exception:  # pragma: no cover - dependency missing at runtime
        return None


def local_lan_ip(bind):
    """Best-effort LAN address for the mapping's internal client."""
    if bind and bind not in ("0.0.0.0", "::"):
        return bind
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.168.1.1", 9))
        return probe.getsockname()[0]
    except OSError:
        try:
            probe.connect(("8.8.8.8", 53))
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"
    finally:
        probe.close()


class WanDirect:
    """Owns one UPnP mapping lifecycle and its status."""

    def __init__(self, port, bind):
        self.port = int(port)
        self.local_ip = local_lan_ip(bind)
        self.status = {"enabled": True, "mapped": False, "external_ip": None,
                       "port": self.port, "gateway": None, "error": None}
        self._service = None

    async def start(self):
        self.status = await asyncio.to_thread(self._map_sync)
        return self.status

    def _find_service(self):
        upnpclient = _upnp()
        if upnpclient is None:
            return None, "upnpclient not installed"
        try:
            devices = upnpclient.discover(timeout=3)
        except Exception as exc:
            return None, "UPnP discovery failed: %s" % exc
        for device in devices:
            for service in getattr(device, "services", []):
                service_type = getattr(service, "service_type", "")
                if ("WANIPConnection" in service_type
                        or "WANPPPConnection" in service_type):
                    return (device, service), None
        return None, "No UPnP IGD found (router UPnP disabled/unsupported or CGNAT)"

    def _map_sync(self):
        found, error = self._find_service()
        if found is None:
            return {**self.status, "mapped": False, "error": error}
        device, service = found
        self._service = service
        try:
            external = service.GetExternalIPAddress()["NewExternalIPAddress"]
            service.AddPortMapping(
                NewRemoteHost="", NewExternalPort=self.port, NewProtocol="TCP",
                NewInternalPort=self.port, NewInternalClient=self.local_ip,
                NewEnabled="1", NewPortMappingDescription=DESCRIPTION,
                NewLeaseDuration=LEASE_SECONDS)
        except Exception as exc:
            self._service = None
            return {**self.status, "mapped": False,
                    "gateway": getattr(device, "friendly_name", "UPnP IGD"),
                    "error": "UPnP mapping failed: %s" % exc}
        log.info("WAN direct: mapped TCP %s -> %s:%s (external %s)",
                 self.port, self.local_ip, self.port, external)
        return {"enabled": True, "mapped": True, "external_ip": external,
                "port": self.port, "gateway": getattr(device, "friendly_name", "UPnP IGD"),
                "error": None}

    async def refresh(self):
        if self._service is None:
            return self.status
        try:
            await asyncio.to_thread(
                self._service.AddPortMapping,
                NewRemoteHost="", NewExternalPort=self.port, NewProtocol="TCP",
                NewInternalPort=self.port, NewInternalClient=self.local_ip,
                NewEnabled="1", NewPortMappingDescription=DESCRIPTION,
                NewLeaseDuration=LEASE_SECONDS)
        except Exception as exc:  # pragma: no cover - router dependent
            log.warning("WAN direct: lease renewal failed: %s", exc)
        return self.status

    async def stop(self):
        service = self._service
        self._service = None
        if service is None:
            return
        try:
            await asyncio.to_thread(
                service.DeletePortMapping, NewRemoteHost="",
                NewExternalPort=self.port, NewProtocol="TCP")
            log.info("WAN direct: mapping removed")
        except Exception as exc:  # pragma: no cover
            log.warning("WAN direct: could not remove mapping: %s", exc)
        self.status = {**self.status, "mapped": False}
