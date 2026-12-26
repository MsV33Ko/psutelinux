"""Telegram bot using long polling and the standard library only."""
import html
import json
import os
import socket
import time
import urllib.error
import urllib.request

import psutil

from . import db, status
from .logger import error, info, warn

TITLE = "<b>PsuteLinux</b>"

HELP = f"""{TITLE} · System Monitor

<b>Overview</b>
/status — Dashboard
/history <code>[hours]</code> — Average and peak

<b>Resources</b>
/cpu — Processor
/ram — Memory and swap
/disk — Root filesystem
/temps — Temperatures

<b>Network</b>
/net — Traffic and interfaces
/ports — Listening ports

<b>Account</b>
/id — Your Telegram ID"""


def _level(percent: float) -> str:
    return "🔴" if percent >= 90 else "🟡" if percent >= 70 else "🟢"


def _bar(percent: float, width: int = 12) -> str:
    filled = min(width, max(0, round(percent / 100 * width)))
    return "█" * filled + "░" * (width - filled)


def _gauge(label: str, percent: float) -> str:
    return f"{_level(percent)} <b>{label}</b>  {percent:.1f}%\n<code>{_bar(percent)}</code>"


def _table(rows: list) -> str:
    """Aligned monospace block from (label, value) pairs."""
    width = max(len(label) for label, _ in rows)
    body = "\n".join(f"{label:<{width}}  {value}" for label, value in rows)
    return f"<pre>{html.escape(body)}</pre>"


def cpu_text() -> str:
    percent = status.cpu_percentage()
    return f"{_gauge('CPU', percent)}\n{_table([('Logical cores', os.cpu_count())])}"


def ram_text() -> str:
    m = status.ram()
    if not m:
        return "⚠️ Memory data is unavailable."
    swap = m["swap_percent"]
    return "\n".join([
        _gauge("Memory", m["percent"]),
        _table([("Used", f"{m['used_gb']} GiB"), ("Available", f"{m['available_gb']} GiB"),
                ("Total", f"{m['total_gb']} GiB")]),
        _gauge("Swap", swap),
        _table([("Used", f"{m['swap_used_gb']} GiB"), ("Total", f"{m['swap_total_gb']} GiB")]),
    ])


def disk_text() -> str:
    d = status.disk("/")
    if not d:
        return "⚠️ Disk data is unavailable."
    return _gauge("Disk /", d["percent"]) + "\n" + _table(
        [("Used", f"{d['used_gb']} GiB"), ("Free", f"{d['free_gb']} GiB"),
         ("Total", f"{d['total_gb']} GiB")])


def temps_text() -> str:
    readings = status.temps()
    if not readings:
        return "🌡 <b>Temperatures</b>\nNo sensors detected."
    return "🌡 <b>Temperatures</b>\n" + _table(
        [(name, f"{value:.1f} °C") for name, value in readings.items()])


def net_text() -> str:
    io = status.net_io()
    parts = ["🌐 <b>Network</b>",
             _table([("Sent", f"{io.get('bytes_sent_gb', '?')} GiB"),
                     ("Received", f"{io.get('bytes_recv_gb', '?')} GiB")])]
    interfaces = list(status.net_interfaces().items())
    for name, i in interfaces[:20]:
        dot = "🟢" if i["is_up"] else "⚪"
        address = ", ".join(i["ipv4"]) or "no IPv4"
        parts.append(f"{dot} <b>{html.escape(name)}</b>  <code>{html.escape(address)}</code>")
    if len(interfaces) > 20:
        parts.append(f"… and {len(interfaces) - 20} more")
    return "\n".join(parts)


def ports_text() -> str:
    current = status.listening_ports()
    if current is None:
        return "⚠️ Port data is unavailable."
    ports = sorted({(port, proto, ip) for proto, ip, port, _ in current})
    if not ports:
        return "🔌 <b>Listening ports</b>\nNone visible."
    rows = [(f"{proto.upper()} {port}", ip) for port, proto, ip in ports[:40]]
    more = f"\n… and {len(ports) - 40} more" if len(ports) > 40 else ""
    return "🔌 <b>Listening ports</b>\n" + _table(rows) + more


def history_text(args: list) -> str:
    try:
        hours = min(max(int(args[0]), 1), 720) if args else 1
    except ValueError:
        return "Usage: <code>/history 6</code>"
    count, cpu_avg, cpu_max, ram_avg, ram_max, temp_max = db.summary(hours)
    if not count:
        return "📈 No data collected yet."
    fmt = lambda value, unit: "n/a" if value is None else f"{value:.1f}{unit}"
    return (f"📈 <b>Last {hours} h</b> · {count} samples\n" + _table(
        [("CPU average", fmt(cpu_avg, "%")), ("CPU peak", fmt(cpu_max, "%")),
         ("RAM average", fmt(ram_avg, "%")), ("RAM peak", fmt(ram_max, "%")),
         ("Temp peak", fmt(temp_max, " °C"))]))


def _uptime() -> str:
    seconds = int(time.time() - psutil.boot_time())
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    return f"{days}d {hours}h {rest // 60}m"


def status_text() -> str:
    parts = [f"🖥 {TITLE} · <code>{html.escape(socket.gethostname())}</code>",
             f"⏱ Uptime: {_uptime()}", "",
             _gauge("CPU", status.cpu_percentage())]
    memory, root = status.ram(), status.disk("/")
    if memory:
        parts.append(_gauge("Memory", memory["percent"]))
    if root:
        parts.append(_gauge("Disk /", root["percent"]))
    readings = status.temps()
    if readings:
        parts.append(f"🌡 <b>Max temp</b>  {max(readings.values()):.1f} °C")
    parts.append(f"\n<i>Updated {time.strftime('%H:%M:%S')}</i>")
    return "\n".join(parts)


COMMANDS = {"/status": status_text, "/cpu": cpu_text, "/ram": ram_text,
            "/disk": disk_text, "/temps": temps_text, "/net": net_text,
            "/ports": ports_text}

KEYBOARD = {"inline_keyboard": [
    [{"text": "📊 Dashboard", "callback_data": "/status"}],
    [{"text": "⚙️ CPU", "callback_data": "/cpu"},
     {"text": "🧠 Memory", "callback_data": "/ram"},
     {"text": "💾 Disk", "callback_data": "/disk"}],
    [{"text": "🌐 Network", "callback_data": "/net"},
     {"text": "🔌 Ports", "callback_data": "/ports"},
     {"text": "🌡 Temps", "callback_data": "/temps"}],
    [{"text": "📈 History", "callback_data": "/history"}],
]}

MENU = [("status", "Dashboard"), ("cpu", "Processor"), ("ram", "Memory and swap"),
        ("disk", "Disk usage"), ("net", "Network"), ("ports", "Listening ports"),
        ("temps", "Temperatures"), ("history", "Average and peak"),
        ("help", "All commands"), ("id", "Your Telegram ID")]


class TelegramBot:
    def __init__(self, token: str, allowed_ids, base_url="https://api.telegram.org"):
        self._base = f"{base_url}/bot{token}/"  # secret: never log this
        self.allowed_ids = allowed_ids
        self.offset = 0
        self.retry_at = 0.0  # set when Telegram asks us to slow down

    def api(self, method: str, params: dict, timeout: int = 15):
        request = urllib.request.Request(
            self._base + method, data=json.dumps(params).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)["result"]

    def _deliver(self, chat_id: int, text: str) -> None:
        self.api("sendMessage", {"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                                 "reply_markup": KEYBOARD})

    def send(self, chat_id: int, text: str) -> bool:
        """True if the message was delivered or saved for a later retry."""
        if time.monotonic() >= self.retry_at:
            try:
                self._deliver(chat_id, text)
                return True
            except Exception as e:
                warn(f"sendMessage failed: {_describe(e)}")
                if _permanent(e):
                    return False
                self._note_rate_limit(e)
        try:
            db.queue_message(chat_id, text)
            return True
        except Exception as e:
            error(f"could not queue message: {e}")
            return False

    def flush_outbox(self) -> None:
        """Send saved messages, oldest first; stop at the first temporary failure."""
        if time.monotonic() < self.retry_at:
            return
        for message_id, ts, chat_id, text in db.pending_messages():
            if chat_id in self.allowed_ids:
                when = time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))
                try:
                    self._deliver(chat_id, f"🕓 <i>Delayed message from {when}</i>\n\n{text}")
                except Exception as e:
                    warn(f"retry failed: {_describe(e)}")
                    if not _permanent(e):
                        self._note_rate_limit(e)
                        return
            db.delete_message(message_id)

    def _note_rate_limit(self, exc: Exception) -> None:
        delay = _retry_after(exc)
        if delay:
            self.retry_at = time.monotonic() + delay

    def broadcast(self, text: str) -> bool:
        results = [self.send(chat_id, text) for chat_id in self.allowed_ids]
        return any(results)

    def reply_for(self, message: dict):
        chat = message.get("chat", {})
        user_id = message.get("from", {}).get("id")
        parts = message.get("text", "").split()
        # Private chats only, so group members never see system details.
        if chat.get("type") != "private" or not parts:
            return None
        command = parts[0].split("@")[0].lower()
        if command == "/id":
            return f"Your Telegram ID: <code>{user_id}</code>"
        if user_id not in self.allowed_ids:
            warn(f"rejected user id {user_id}")
            return ("⛔ <b>Access denied</b>\nSend /id and add the number to "
                    "<code>TELEGRAM_ALLOWED_IDS</code>.")
        if command == "/history":
            return history_text(parts[1:])
        handler = COMMANDS.get(command)
        return handler() if handler else HELP

    def on_button(self, query: dict) -> None:
        """Handle a keyboard tap by editing the message in place."""
        try:
            self.api("answerCallbackQuery", {"callback_query_id": query["id"]})
            message = query.get("message")
            if not message:
                return
            reply = self.reply_for({"chat": message["chat"], "from": query["from"],
                                    "text": query.get("data", "")})
            if reply:
                self.api("editMessageText", {
                    "chat_id": message["chat"]["id"], "message_id": message["message_id"],
                    "text": reply, "parse_mode": "HTML", "reply_markup": KEYBOARD})
        except urllib.error.HTTPError as e:
            if e.code != 400:  # 400: content unchanged or message too old
                warn(f"button failed: {_describe(e)}")
        except Exception as e:
            warn(f"button failed: {_describe(e)}")

    def register_menu(self) -> None:
        """Fill Telegram's command menu; not essential if it fails."""
        try:
            self.api("setMyCommands", {"commands": [
                {"command": c, "description": d} for c, d in MENU]})
        except Exception as e:
            warn(f"setMyCommands failed: {_describe(e)}")

    def poll_once(self) -> None:
        updates = self.api("getUpdates", timeout=40, params={"offset": self.offset, "timeout": 30})
        self.flush_outbox()  # getUpdates worked, so we are online
        for update in updates:
            self.offset = update["update_id"] + 1
            if "callback_query" in update:
                self.on_button(update["callback_query"])
                continue
            message = update.get("message")
            if not message:
                continue
            try:
                reply = self.reply_for(message)
            except Exception as e:
                error(f"command failed: {e}")
                reply = "⚠️ Something went wrong. Check the service log."
            if reply:
                self.send(message["chat"]["id"], reply)

    def run(self, stop) -> None:
        info("Telegram bot started")
        self.register_menu()
        while not stop.is_set():
            try:
                self.poll_once()
            except Exception as e:
                if isinstance(e, urllib.error.HTTPError) and e.code == 401:
                    error("Telegram rejected the token (401): check TELEGRAM_BOT_TOKEN")
                    stop.wait(300)
                    continue
                warn(f"polling failed: {_describe(e)}")
                stop.wait(_retry_after(e) or 10)


def _permanent(exc: Exception) -> bool:
    """Bad request or blocked bot: retrying would never succeed."""
    return isinstance(exc, urllib.error.HTTPError) and exc.code in (400, 403)


def _retry_after(exc: Exception) -> int:
    """Seconds Telegram asks us to wait after HTTP 429, otherwise 0."""
    if not (isinstance(exc, urllib.error.HTTPError) and exc.code == 429):
        return 0
    try:
        return int(json.load(exc)["parameters"]["retry_after"])
    except Exception:
        return 30


def _describe(exc: Exception) -> str:
    """Error text that cannot contain the token-bearing URL."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__
