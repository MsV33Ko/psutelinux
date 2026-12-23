import psutil
from .logger import debug, critical, info, warn, error


def _to_gb(value: int) -> float:
    return round(value / (1024 ** 3), 2)


def cpu_percentage(interval: float = 0.5) -> float:
    try:
        return float(psutil.cpu_percent(interval=interval))
    except Exception as e:
        error(f"cpu_percentage failed: {e}")
        return 0.0


def ram() -> dict:
    try:
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        cached_gb = _to_gb(getattr(mem, "cached", 0))
        return {
            "total_gb": _to_gb(mem.total),
            "available_gb": _to_gb(mem.available),
            "used_gb": _to_gb(mem.used),
            "free_gb": _to_gb(mem.free),
            "cached_gb": cached_gb,
            "percent": float(mem.percent),
            "swap_total_gb": _to_gb(swap.total),
            "swap_used_gb": _to_gb(swap.used),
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
            "total_gb": _to_gb(usage.total),
            "used_gb": _to_gb(usage.used),
            "free_gb": _to_gb(usage.free),
            "percent": float(usage.percent),
        }
    except Exception as e:
        debug(f"disk failed for {path}: {e}")
        return {}


def net_interfaces() -> dict:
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


def net_io() -> dict:
    try:
        io = psutil.net_io_counters(pernic=False)
        return {
            "bytes_sent_gb": _to_gb(io.bytes_sent),
            "bytes_recv_gb": _to_gb(io.bytes_recv),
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