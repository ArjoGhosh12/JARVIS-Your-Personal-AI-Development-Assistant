import os
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.productivity.database import ProductivityDatabase
from core.productivity.notification_delivery import NotificationDeliveryManager
from core.productivity.notification_client import NotificationClient, StandbyAnnouncements
from core.productivity.recurrence_manager import RecurrenceManager
from core.productivity.reminder_scheduler import ReminderScheduler
from core.productivity import productivity_api as api


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = ProductivityDatabase(Path(temp.name) / "test.db")
        rid = RecurrenceManager(self.db).create_recurring_reminder(
            "drink water", "every day at 7 am")["reminder_id"]
        past = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.db.execute("UPDATE reminders SET scheduled_at=? WHERE id=?", (past.isoformat(), rid))
        self.assertEqual(ReminderScheduler(self.db).run_once()["queued"], 1)
        self.nid = self.db.fetch_one("SELECT id FROM notification_queue")["id"]
        self.manager = NotificationDeliveryManager(self.db)

    def reopen(self):
        return NotificationDeliveryManager(ProductivityDatabase(self.db.path))

    def report(self, item, ok=True):
        return self.manager.report(self.nid, "voice", "a", item["token"], ok)

    def test_spoken_command_to_delivery(self):
        from core.productivity.productivity_commands import handle_productivity_command
        from core.productivity.reminder_manager import ReminderManager
        database = ProductivityDatabase(self.db.path.with_name("command.db"))
        with patch("core.productivity.productivity_tools.reminder_manager", ReminderManager(database)):
            reply = handle_productivity_command("Hey Jarvis, remind me to drink water in 1 minute")
        self.assertIn("drink water", reply)
        stored = database.fetch_one("SELECT * FROM reminders")
        due = datetime.fromisoformat(stored["scheduled_at"])
        self.assertAlmostEqual((due - datetime.now(timezone.utc)).total_seconds(), 60, delta=5)
        self.assertEqual(ReminderScheduler(database).run_once()["queued"], 0)
        database.execute("UPDATE reminders SET scheduled_at=?",
                         ((datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),))
        self.assertEqual(ReminderScheduler(database).run_once()["queued"], 1)
        manager = NotificationDeliveryManager(ProductivityDatabase(database.path))
        self.assertEqual(manager.claim("voice", "engine")["title"], "drink water")
        self.assertEqual(manager.claim("visual", "island")["title"], "drink water")

    def test_legacy_migration(self):
        self.manager.queue.acknowledge(self.nid)
        for _ in range(2):
            manager = self.reopen()
            self.assertEqual(manager.status(self.nid)["notification_status"], "acknowledged")
            self.assertIsNone(manager.claim("voice", "a"))
        self.assertTrue(self.db.integrity_check()["success"])

    def test_concurrent(self):
        managers = [self.reopen() for _ in range(6)]
        with ThreadPoolExecutor(6) as pool:
            claims = list(pool.map(lambda m: m.claim("voice", "a"), managers))
        self.assertEqual(sum(map(bool, claims)), 1)
        self.assertTrue(self.manager.claim("visual", "b"))

    def test_restart_and_ack(self):
        item = self.manager.claim("voice", "a")
        self.assertFalse(self.manager.report(self.nid, "voice", "b", item["token"], True))
        self.assertTrue(self.report(item))
        self.assertTrue(self.report(item))
        self.assertIsNone(self.reopen().claim("voice", "a"))
        visual = self.manager.claim("visual", "b")
        self.assertEqual(visual["notification_status"], "announced")
        self.assertTrue(self.manager.report(self.nid, "visual", "b", visual["token"], True))
        self.assertEqual(self.reopen().active("visual")["visual_delivery_status"], "displayed")
        self.manager.queue.acknowledge(self.nid)
        self.assertIsNone(self.reopen().active("visual"))
        self.assertEqual(self.db.fetch_one("SELECT status FROM reminders")["status"], "pending")

    def test_retries(self):
        for _ in range(3):
            item = self.manager.claim("voice", "a")
            self.assertTrue(self.report(item, False))
            self.assertIsNone(self.manager.claim("voice", "a"))
            self.db.execute("UPDATE notification_delivery SET retry_at=NULL")
        self.assertIsNone(self.reopen().claim("voice", "a"))
        self.assertEqual(self.manager.status(self.nid)["voice_delivery_status"], "failed")

    def test_expiration(self):
        old = self.manager.claim("voice", "a")
        self.db.execute("UPDATE notification_delivery SET expires='2000'")
        new = self.reopen().claim("voice", "a")
        self.assertFalse(self.report(old))
        self.assertTrue(self.report(new))

    def test_snooze(self):
        original = self.db.fetch_one("SELECT * FROM reminders")
        old = self.manager.claim("voice", "a")
        self.assertTrue(self.manager.snooze(self.nid))
        self.assertFalse(self.manager.snooze(self.nid))
        self.assertFalse(self.report(old))
        manager = self.reopen()
        self.assertIsNone(manager.active("visual"))
        self.assertIsNone(manager.claim("voice", "a"))
        due = datetime.fromisoformat(manager.status(self.nid)["scheduled_at"])
        self.assertAlmostEqual((due - datetime.now(timezone.utc)).total_seconds(), 600, delta=5)
        with patch("core.productivity.notification_delivery.utc_now", return_value=due.isoformat()):
            self.assertTrue(manager.claim("voice", "a"))
            self.assertIsNone(manager.claim("voice", "a"))
        self.assertEqual(original, self.db.fetch_one("SELECT * FROM reminders"))
        self.assertEqual(len(self.db.fetch_all("SELECT * FROM notification_queue")), 1)

    def test_api(self):
        app = FastAPI()
        app.include_router(api.router)
        path = "/api/productivity/notifications"
        key = "x" * 40
        with patch.dict(os.environ, JARVIS_MEMORY_KEY=key), patch.object(api, "delivery", self.manager):
            local = TestClient(app, client=("127.0.0.1", 1234))
            self.assertEqual(local.get(path + "/active").status_code, 401)
            headers = {"X-Memory-Key": key}
            self.assertEqual(TestClient(app).get(path + "/active", headers=headers).status_code, 403)
            local.headers.update(headers)
            body = {"channel": "voice", "owner": "a"}
            item = local.post(path + "/claim", json=body).json()["notification"]
            body["token"] = item["token"]
            endpoint = path + "/" + self.nid
            self.assertEqual(local.post(endpoint + "/delivery/success", json=body).status_code, 200)
            self.assertNotIn("token", local.get(endpoint + "/status").text)
            self.assertEqual(local.post(endpoint + "/snooze").status_code, 200)

    def test_offline(self):
        with patch.dict(os.environ, JARVIS_MEMORY_KEY="x" * 40):
            client = NotificationClient("voice")
        with patch.object(client.session, "request", side_effect=requests.ConnectionError) as request:
            self.assertIsNone(client.poll())
            self.assertIsNone(client.poll())
            self.assertEqual(request.call_count, 1)
            client.close()
            self.assertIsNone(client.claim())
            self.assertEqual(request.call_count, 1)

    def test_standby(self):
        speak = Mock(side_effect=[RuntimeError(), True])
        worker = StandbyAnnouncements(speak)
        self.addCleanup(worker.close)
        with patch.object(worker.client, "poll", return_value={
                "status": "STANDBY", "notification": {"title": "drink water"}}), patch.object(
                worker.client, "claim", return_value={"title": "drink water"}), patch.object(
                worker.client, "report") as report:
            self.assertFalse(worker.ready())
            worker.pending.result(timeout=2)
            self.assertTrue(worker.ready())
            worker.play()
            worker.play()
            self.assertEqual([call.args[1] for call in report.call_args_list], [False, True])
            self.assertIn("drink water", speak.call_args.args[0])

    def test_island(self):
        with patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"):
            from PySide6.QtWidgets import QApplication
            from PySide6.QtTest import QTest
            from desktop.dynamic_island_widget import DynamicIsland
            app = QApplication.instance() or QApplication([])
            with patch.object(DynamicIsland, "fetch_state", lambda self: None), patch(
                    "desktop.dynamic_island_widget.NotificationClient") as factory:
                client = factory.return_value
                client.next_poll = 0
                client.poll.return_value = None
                island = DynamicIsland()
                island.show()
                card = island.card
                try:
                    for button, action in ((card.ack, "acknowledge"), (card.snooze, "snooze")):
                        client.report.reset_mock()
                        item = self.manager.status(self.nid)
                        client.poll.side_effect = [{"notification": item}] + [None] * 40
                        client.claim.return_value = dict(item, token="mock")
                        QTest.qWait(1100)
                        self.assertEqual(island.height(), 220)
                        self.assertTrue(card.isVisible())
                        client.report.assert_called_once()
                        self.assertTrue(client.report.call_args.args[1])
                        island.set_status("LISTENING")
                        QTest.qWait(450)
                        self.assertEqual(island.height(), 307)
                        button.click()
                        QTest.qWait(900)
                        self.assertEqual(client.action.call_args.args[1], action)
                        self.assertFalse(card.isVisible())
                        self.assertEqual(island.height(), 125)
                        island.set_status("STANDBY")
                finally:
                    card.stop()
                    island.close()
                    app.processEvents()

    def test_serialization(self):
        from voice.text_to_speech import TextToSpeech
        engine = object.__new__(TextToSpeech)
        events = []

        def play(text):
            events.append(text)
            time.sleep(0.03)
            events.append(text)
        engine._play = play
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(engine.speak, ["conversation", "announcement"]))
        self.assertEqual(events[0], events[1])


if __name__ == "__main__":
    unittest.main()
