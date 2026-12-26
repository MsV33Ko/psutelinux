"""Telegram bot using long polling and the standard library only."""
import json
import socket
import time
import urllib.error
import urllib.request

from . import db, status
from .logger import error, info, warn

HELP = """أوامر PsuteLinux:
/status - ملخص الحالة
/cpu - المعالج
/ram - الذاكرة وswap
/disk - القرص
/net - الشبكة
/temps - الحرارة
/ports - المنافذ المفتوحة
/history [ساعات] - المتوسط والأقصى
/id - معرفك في تيليغرام"""


def cpu_text() -> str:
    return f"CPU: {status.cpu_percentage()}%"


def ram_text() -> str:
    m = status.ram()
    if not m:
        return "تعذرت قراءة الذاكرة"
    return (f"RAM: {m['percent']}% ({m['used_gb']}/{m['total_gb']} GiB)\n"
            f"المتاح: {m['available_gb']} GiB\n"
            f"Swap: {m['swap_percent']}% ({m['swap_used_gb']}/{m['swap_total_gb']} GiB)")


def disk_text() -> str:
    d = status.disk("/")
    if not d:
        return "تعذرت قراءة القرص"
    return (f"Disk /: {d['percent']}% ({d['used_gb']}/{d['total_gb']} GiB)\n"
            f"الفارغ: {d['free_gb']} GiB")


def temps_text() -> str:
    t = status.temps()
    return "\n".join(f"{k}: {v}°C" for k, v in t.items()) or "لا توجد حساسات حرارة"


def net_text() -> str:
    io = status.net_io()
    lines = [f"المرسل: {io.get('bytes_sent_gb', '?')} GiB",
             f"المستقبل: {io.get('bytes_recv_gb', '?')} GiB"]
    for name, i in status.net_interfaces().items():
        state = "🟢" if i["is_up"] else "🔴"
        lines.append(f"{state} {name}: {', '.join(i['ipv4']) or '-'}")
    return "\n".join(lines)


def ports_text() -> str:
    ports = sorted({(p, port, ip) for p, ip, port, _ in status.listening_ports()},
                   key=lambda x: (x[0], x[1], x[2]))
    return "\n".join(f"{p} {ip}:{port}" for p, port, ip in ports) or "لا توجد منافذ ظاهرة"


def history_text(args: list) -> str:
    try:
        hours = min(max(int(args[0]), 1), 720) if args else 1
    except ValueError:
        return "استخدم: /history 6"
    count, cpu_avg, cpu_max, ram_avg, ram_max, temp_max = db.summary(hours)
    if not count:
        return "لا توجد بيانات بعد"
    fmt = lambda v: "-" if v is None else f"{v:.1f}"
    return (f"آخر {hours} ساعة ({count} عينة)\n"
            f"CPU: متوسط {fmt(cpu_avg)}% / أقصى {fmt(cpu_max)}%\n"
            f"RAM: متوسط {fmt(ram_avg)}% / أقصى {fmt(ram_max)}%\n"
            f"أقصى حرارة: {fmt(temp_max)}°C")


def status_text() -> str:
    return "\n\n".join([f"🖥 {socket.gethostname()}", cpu_text(), ram_text(),
                        disk_text(), temps_text()])


COMMANDS = {"/status": status_text, "/cpu": cpu_text, "/ram": ram_text,
            "/disk": disk_text, "/temps": temps_text, "/net": net_text,
            "/ports": ports_text}


class TelegramBot:
    def __init__(self, token: str, allowed_ids, base_url="https://api.telegram.org"):
        self._base = f"{base_url}/bot{token}/"  # secret: never log this
        self.allowed_ids = allowed_ids
        self.offset = 0

    def api(self, method: str, params: dict, timeout: int = 15):
        request = urllib.request.Request(
            self._base + method, data=json.dumps(params).encode(),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)["result"]

    def _deliver(self, chat_id: int, text: str) -> None:
        self.api("sendMessage", {"chat_id": chat_id, "text": text[:4000]})

    def send(self, chat_id: int, text: str) -> bool:
        """True if the message was delivered or saved for a later retry."""
        try:
            self._deliver(chat_id, text)
            return True
        except Exception as e:
            warn(f"sendMessage failed: {_describe(e)}")
            if _permanent(e):
                return False
        try:
            db.queue_message(chat_id, text)
            return True
        except Exception as e:
            error(f"could not queue message: {e}")
            return False

    def flush_outbox(self) -> None:
        """Send saved messages, oldest first; stop at the first temporary failure."""
        for message_id, ts, chat_id, text in db.pending_messages():
            if chat_id in self.allowed_ids:
                when = time.strftime("%Y-%m-%d %H:%M", time.localtime(ts))
                try:
                    self._deliver(chat_id, f"🕓 رسالة مؤجلة من {when}\n{text}")
                except Exception as e:
                    warn(f"retry failed: {_describe(e)}")
                    if not _permanent(e):
                        return
            db.delete_message(message_id)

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
            return f"معرفك: {user_id}"
        if user_id not in self.allowed_ids:
            warn(f"rejected user id {user_id}")
            return "⛔ غير مصرح. أرسل /id وأضف الرقم إلى TELEGRAM_ALLOWED_IDS"
        if command == "/history":
            return history_text(parts[1:])
        handler = COMMANDS.get(command)
        return handler() if handler else HELP

    def poll_once(self) -> None:
        updates = self.api("getUpdates", timeout=40, params={"offset": self.offset, "timeout": 30})
        self.flush_outbox()  # getUpdates worked, so we are online
        for update in updates:
            self.offset = update["update_id"] + 1
            message = update.get("message")
            if not message:
                continue
            try:
                reply = self.reply_for(message)
            except Exception as e:
                error(f"command failed: {e}")
                reply = "حدث خطأ، راجع السجل"
            if reply:
                self.send(message["chat"]["id"], reply)

    def run(self, stop) -> None:
        info("Telegram bot started")
        while not stop.is_set():
            try:
                self.poll_once()
            except Exception as e:
                warn(f"polling failed: {_describe(e)}")
                stop.wait(10)


def _permanent(exc: Exception) -> bool:
    """Bad request or blocked bot: retrying would never succeed."""
    return isinstance(exc, urllib.error.HTTPError) and exc.code in (400, 403)


def _describe(exc: Exception) -> str:
    """Error text that cannot contain the token-bearing URL."""
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    return type(exc).__name__
