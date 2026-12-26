import io
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from modules import config, db
from modules.bot import TelegramBot
from modules.collector import Collector


def message(text, user=1, chat="private"):
    return {"text": text, "from": {"id": user}, "chat": {"id": user, "type": chat}}


class AppTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = mock.patch.dict(os.environ, {"PSUTELINUX_DATA_DIR": tmp.name})
        env.start()
        self.addCleanup(env.stop)
        db.init()
        self.bot = TelegramBot("x", frozenset({1}))

    def test_authorization(self):
        self.assertIn("CPU", self.bot.reply_for(message("/status")))
        self.assertIn("⛔", self.bot.reply_for(message("/status", user=2)))
        self.assertIn("2", self.bot.reply_for(message("/id", user=2)))
        self.assertIsNone(self.bot.reply_for(message("/status", chat="group")))

    def test_all_commands(self):
        for cmd in "/cpu /ram /disk /net /temps /ports /history /help".split():
            self.assertTrue(self.bot.reply_for(message(cmd)), cmd)

    def test_collect_and_alert_cooldown(self):
        with mock.patch.dict(os.environ, {"CPU_ALERT": "0", "RAM_ALERT": "101",
                                          "DISK_ALERT": "101", "TEMP_ALERT": "999",
                                          "ALERT_SAMPLES": "1"}):
            cfg = config.load()
        sent = []
        collector = Collector(cfg, notify=lambda t: sent.append(t) or True)
        collector.tick()
        collector.tick()
        self.assertEqual(db.summary(1)[0], 2)
        self.assertEqual(len(sent), 1)

    def test_timeout_is_queued_then_resent(self):
        with mock.patch.object(self.bot, "api", side_effect=TimeoutError):
            self.assertTrue(self.bot.send(1, "disk error"))
            self.bot.flush_outbox()
        self.assertEqual(len(db.pending_messages()), 1)
        with mock.patch.object(self.bot, "api") as api:
            self.bot.flush_outbox()
        self.assertIn("disk error", api.call_args[0][1]["text"])
        self.assertEqual(db.pending_messages(), [])

    def test_permanent_failure_is_not_queued(self):
        blocked = urllib.error.HTTPError("u", 403, "Forbidden", {}, None)
        with mock.patch.object(self.bot, "api", side_effect=blocked):
            self.assertFalse(self.bot.send(1, "x"))
        self.assertEqual(db.pending_messages(), [])

    def test_buttons_are_authorized(self):
        def tap(user):
            return {"id": "q", "from": {"id": user}, "data": "/status",
                    "message": {"message_id": 5, "chat": {"id": user, "type": "private"}}}
        with mock.patch.object(self.bot, "api") as api:
            self.bot.on_button(tap(1))
            self.assertIn("Uptime", api.call_args[0][1]["text"])
            self.bot.on_button(tap(2))
            self.assertIn("Access denied", api.call_args[0][1]["text"])

    def test_alert_needs_consecutive_samples_and_recovers(self):
        with mock.patch.dict(os.environ, {"ALERT_SAMPLES": "3", "CPU_ALERT": "90"}):
            cfg = config.load()
        sent = []
        collector = Collector(cfg, notify=lambda t: sent.append(t) or True)

        def check(cpu):
            collector._check_alerts({"cpu_pct": cpu, "ram": {}, "disk": {}, "max_temp_c": None})

        for cpu in (99, 99, 10, 99, 99):
            check(cpu)
        self.assertEqual(sent, [])
        check(99)
        self.assertIn("Alert", sent[-1])
        for _ in range(3):
            check(10)
        self.assertEqual(len(sent), 2)
        self.assertIn("Recovered", sent[-1])

    def test_port_read_failure_keeps_state(self):
        collector = Collector(config.load())
        collector.ports = {("tcp", "0.0.0.0", 22, 1)}
        with mock.patch("modules.status.listening_ports", return_value=None):
            collector._track_ports(1)
            self.assertIn("unavailable", self.bot.reply_for(message("/ports")))
        self.assertEqual(len(collector.ports), 1)

    def test_bad_config_names_the_variable(self):
        for name in ("TELEGRAM_ALLOWED_IDS", "CPU_ALERT"):
            with mock.patch.dict(os.environ, {name: "@me"}):
                with self.assertRaisesRegex(config.ConfigError, name):
                    config.load()

    def test_rate_limit_delays_sending(self):
        body = io.BytesIO(b'{"parameters": {"retry_after": 60}}')
        limited = urllib.error.HTTPError("u", 429, "Too Many", {}, body)
        with mock.patch.object(self.bot, "api", side_effect=limited) as api:
            self.assertTrue(self.bot.send(1, "a"))
            self.assertTrue(self.bot.send(1, "b"))
            self.bot.flush_outbox()
        self.assertEqual(api.call_count, 1)
        self.assertEqual(len(db.pending_messages()), 2)


if __name__ == "__main__":
    unittest.main()
