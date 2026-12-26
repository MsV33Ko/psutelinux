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
                                          "DISK_ALERT": "101", "TEMP_ALERT": "999"}):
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


if __name__ == "__main__":
    unittest.main()
