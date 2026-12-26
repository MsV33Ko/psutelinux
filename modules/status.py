import time
from typing import Optional

import psutil
from .logger import debug, critical, info, warn, error


def _to_gib(value: int) -> float:
    return round(value / (1024 ** 3), 2)


def cpu_percentage(interval: float = 0.5) -> float:
    try:
        return float(psutil.cpu_percent(interval=interval))
    except Exception as e:
        error(f"cpu_percentage failed: {e}")
        return 0.0


def ram() -> dict:
    """return {
                "total_gb": _to_gib(mem.total),
                "available_gb": _to_gib(mem.available),
                "used_gb": _to_gib(mem.used),
                "free_gb": _to_gib(mem.free),
                "cached_gb": cached_gib,
                "percent": float(mem.percent),
                "swap_total_gb": _to_gib(swap.total),
                "swap_used_gb": _to_gib(swap.used),
                "swap_percent": float(swap.percent),
            }"""
    try:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        cached_gib = _to_gib(getattr(mem, "cached", 0))
        return {
            "total_gb": _to_gib(mem.total),
            "available_gb": _to_gib(mem.available),
            "used_gb": _to_gib(mem.used),
            "free_gb": _to_gib(mem.free),
            "cached_gb": cached_gib,
            "percent": float(mem.percent),
            "swap_total_gb": _to_gib(swap.total),
            "swap_used_gb": _to_gib(swap.used),
            "swap_percent": float(swap.percent),
        }
    except Exception as e:
        error(f"ram failed: {e}")
        return {}


def disk(path: str = "/") -> dict:
    try:
        usage = psutil.disk_usage(path)
        return {
            "path": path,
            "total_gb": _to_gib(usage.total),
            "used_gb": _to_gib(usage.used),
            "free_gb": _to_gib(usage.free),
            "percent": float(usage.percent),
        }
    except Exception as e:
        debug(f"disk failed for {path}: {e}")
        return {}


def net_interfaces() -> dict:
    try:
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        result = {}

        for iface, st in stats.items():
            ipv4 = []
            mac = None
            for addr in addrs.get(iface, []):
                if addr.family == psutil.AF_LINK:
                    mac = addr.address
                elif addr.family.name == "AF_INET":
                    ipv4.append(addr.address)

            result[iface] = {
                "is_up": st.isup,
                "speed_mbps": st.speed,
                "mtu": st.mtu,
                "mac": mac,
                "ipv4": ipv4,
            }
        return result
    except (psutil.AccessDenied, Exception) as e:
        debug(f"net_interfaces failed: {e}")
        return {}


def net_io() -> dict:
    try:
        io = psutil.net_io_counters(pernic=False)
        return {
            "bytes_sent_gb": _to_gib(io.bytes_sent),
            "bytes_recv_gb": _to_gib(io.bytes_recv),
            "packets_sent": io.packets_sent,
            "packets_recv": io.packets_recv,
            "errin": io.errin,
            "errout": io.errout,
            "dropin": io.dropin,
            "dropout": io.dropout,
        }
    except Exception as e:
        warn(f"net_io failed: {e}")
        return {}


def active_sockets(kind: str = "inet", limit: int = 100) -> list:
    rows = []
    try:
        conns = psutil.net_connections(kind=kind)
    except (psutil.AccessDenied, Exception) as e:
        debug(f"net_connections limited: {e}")
        return rows

    for c in conns[:limit]:
        laddr = f"{c.laddr.ip}:{c.laddr.port}" if c.laddr else ""
        raddr = f"{c.raddr.ip}:{c.raddr.port}" if c.raddr else ""
        rows.append({
            "proto": "tcp" if c.type == 1 else "udp",
            "local": laddr,
            "remote": raddr,
            "status": c.status,
            "pid": c.pid,
        })
    return rows


def temps() -> dict:
    try:
        sensors = psutil.sensors_temperatures()
    except Exception as e:
        debug(f"temps failed: {e}")
        return {}

    out = {}
    for chip, entries in sensors.items():
        vals = [e.current for e in entries if e.current is not None]
        if vals:
            out[chip] = max(vals)
    return out


def net_bytes() -> dict:
    """Raw traffic counters in bytes (net_io() returns rounded GiB)."""
    try:
        io = psutil.net_io_counters()
        return {"bytes_sent": io.bytes_sent, "bytes_recv": io.bytes_recv}
    except Exception as e:
        warn(f"net_bytes failed: {e}")
        return {}


def listening_ports() -> Optional[set]:
    """{(proto, ip, port, pid)} for TCP LISTEN and bound UDP sockets; None on failure."""
    try:
        conns = psutil.net_connections(kind="inet")
    except Exception as e:
        debug(f"listening_ports failed: {e}")
        return None
    return {
        ("tcp" if c.type == 1 else "udp", c.laddr.ip, c.laddr.port, c.pid)
        for c in conns
        if c.laddr and (c.status == psutil.CONN_LISTEN or (c.type == 2 and not c.raddr))
    }


def snapshot() -> dict:
    """All metrics stored per sample."""
    temperatures = temps()
    return {
        "ts": int(time.time()),
        "cpu_pct": cpu_percentage(),
        "ram": ram(),
        "disk": disk("/"),
        "temps": temperatures,
        "max_temp_c": max(temperatures.values(), default=None),
        "net": net_bytes(),
    }
