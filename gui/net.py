"""This PC's real networks (with their actual netmasks): broadcast addresses for discovery, and the
list of directly connected networks used to decide whether a device can be reached over the LAN."""
from __future__ import annotations

import ipaddress

from xc.miio import broadcast_for, sweep_addresses


def _entries():
    """(address, prefix length) of every running, non-loopback, non-VPN-tunnel IPv4 interface."""
    from PySide6.QtNetwork import QAbstractSocket, QNetworkInterface
    flag = QNetworkInterface.InterfaceFlag
    for itf in QNetworkInterface.allInterfaces():
        f = itf.flags()
        if not (f & flag.IsUp and f & flag.IsRunning) or f & flag.IsLoopBack or f & flag.IsPointToPoint:
            continue
        for e in itf.addressEntries():
            ip = e.ip()
            if ip.protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol:
                yield ip.toString(), e.prefixLength()


def broadcast_targets() -> list[str] | None:
    """None if the interfaces can't be read - discovery then guesses /24 networks itself."""
    try:
        out = ["255.255.255.255"]
        for addr, prefix in _entries():
            b = broadcast_for(addr, prefix)
            if b and b not in out:
                out.append(b)
        return out
    except Exception:  # noqa: BLE001
        return None


def local_networks() -> list | None:
    """The IPv4 networks this PC is directly connected to (as ipaddress networks), or None if unknown.
    Point-to-point links (/31, /32 - e.g. Tailscale) and link-local addresses don't count."""
    try:
        nets = []
        for addr, prefix in _entries():
            if not 8 <= prefix < 31:
                continue
            net = ipaddress.ip_network(f"{addr}/{prefix}", strict=False)
            if net.is_link_local or net in nets:
                continue
            nets.append(net)
        return nets
    except Exception:  # noqa: BLE001
        return None


def sweep_targets(known: list[dict] | None = None, hosts: bool = True) -> list[str]:
    """Addresses that each get a hello of their own during a scan: the addresses the known devices had
    last time and, with hosts=True, every host of the networks this PC is connected to (up to a /22 each)."""
    nets = local_networks() or []
    first = []
    for d in known or []:
        ip = d.get("ip") or ""
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            continue
        if addr.version == 4 and any(addr in n for n in nets) and ip not in first:
            first.append(ip)
    if not hosts:
        return first
    return first + [a for a in sweep_addresses(nets) if a not in first]
