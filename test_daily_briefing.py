
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from fastapi import FastAPI
from fastapi.testclient import TestClient

from core.productivity import database, briefing_api, briefing_generator as providers
from core.productivity.briefing_scheduler import BriefingScheduler
from core.productivity.briefing_commands import handle_briefing_command, match_command
from core.productivity.briefing_settings import settings, update_settings
from core.productivity.notification_client import StandbyAnnouncements


class BriefingTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name)
        config = path / "settings.json"
        config.write_bytes(database.CONFIG_PATH.read_bytes())
        self.start_patch(patch.object(database, "CONFIG_PATH", config))
        self.db = database.ProductivityDatabase(path / "test.db")
        self.now = datetime(2026, 6, 1, 7, 59, tzinfo=ZoneInfo("Asia/Kolkata"))
        self.engine = self.reopen()
        self.history = self.engine.history
        self.weather = self.mock("get_weather", dict(success=True, city="Test", temperature=25, condition="Clear"))
        self.mock("get_weather_forecast", dict(success=True, forecast=[
            dict(date="2026-06-01", condition="Clear", minimum_temperature=14, maximum_temperature=30)]))
        self.news = self.mock("search_news", dict(results=[dict(title="Research", url="https://example.org")]))
        self.mock("health", dict(cpu_percent=10, ram_percent=20))
        self.mock("projects", [])

    def start_patch(self, p):
        self.addCleanup(p.stop)
        return p.start()

    def mock(self, name, value):
        return self.start_patch(patch.object(providers, name, return_value=value))

    def reopen(self):
        return BriefingScheduler(database.ProductivityDatabase(self.db.path), lambda: self.now)

    def test_empty_manual(self):
        result = self.engine.generate()
        self.assertEqual(result["trigger"], "manual")
        data = result["content"]
        self.assertEqual((data["pending"], data["reminders"]), (0, 0))
        self.assertIn("Clear", result["spoken"])
        self.assertEqual(data["sources"]["news"]["data"][0]["url"], "https://example.org")
        self.assertEqual(self.reopen().history.list()[0]["content"], data)
        self.assertFalse(self.history.list()[0]["delivery"])

    def test_failures(self):
        self.weather.side_effect = TimeoutError()
        self.news.return_value = {"success": False}
        sources = self.engine.generate()["content"]["sources"]
        for key in ("weather", "news"):
            self.assertEqual(sources[key]["status"], "unavailable")
        self.assertEqual(sources["forecast"]["status"], "available")

    def test_priority_limits(self):
        for title, priority, offset in [("Later", "normal", 2), ("Critical", "urgent", 1),
                                        ("Past ** https://example.org", "low", -1)]:
            self.db.execute("""INSERT INTO tasks(id,title,priority,due_at,created_at,updated_at)
                VALUES(?,?,?,?,'','')""", (priority, title, priority, (self.now + timedelta(hours=offset)).isoformat()))
        self.db.execute("""INSERT INTO reminders(id,title,priority,scheduled_at,created_at,updated_at)
            VALUES('r','Dentist','high',?,'','')""", ((self.now + timedelta(hours=1)).isoformat(),))
        update_settings(dict(maximum_spoken_tasks=2, maximum_spoken_reminders=0, maximum_spoken_words=32), self.db)
        result = self.engine.generate()
        speech = result["spoken"]
        self.assertLess(speech.index("Past"), speech.index("Critical"))
        self.assertEqual(result["content"]["highest_priority"], "Critical")
        self.assertEqual(result["content"]["reminders"], 1)
        for word in ("https", "*", "Later", "Dentist"):
            self.assertNotIn(word, speech)
        self.assertLessEqual(len(speech.split()), 32)

    def test_schedule_and_restart(self):
        self.assertIsNone(self.engine.run_once())
        self.engine.generate()
        self.now += timedelta(minutes=1)
        self.assertEqual(self.engine.run_once()["trigger"], "scheduled")
        self.assertIsNone(self.engine.run_once())
        other = self.reopen()
        self.now += timedelta(minutes=10)
        self.assertIsNone(other.run_once())
        self.assertEqual(len(self.history.list()), 2)

    def test_startup(self):
        self.now += timedelta(hours=2)
        other = self.reopen()
        self.assertIsNone(other.run_once())
        self.now += timedelta(seconds=30)
        self.assertEqual(other.run_once()["trigger"], "startup")

    def test_concurrent(self):
        engines = [self.reopen() for _ in range(4)]
        self.db.initialize()
        self.now += timedelta(minutes=1)
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda e: e.run_once(), engines))
        self.assertEqual(sum(map(bool, results)), 1)
        self.assertEqual(self.weather.call_count, 1)

    def test_generation_retry(self):
        self.now += timedelta(minutes=1)
        with patch.object(self.engine.generator, "generate", side_effect=RuntimeError()) as call:
            for _ in range(5):
                self.engine.run_once()
                self.now += timedelta(minutes=1)
            self.assertEqual(call.call_count, 3)
        self.assertEqual(self.engine.status()["today"]["state"], "failed")

    def test_expired_claim(self):
        self.now += timedelta(minutes=1)
        self.history.reserve(self.now, settings(), "scheduled")
        other = self.reopen()
        self.now += timedelta(seconds=121)
        self.assertIsNotNone(other.run_once())

    def test_delivery(self):
        self.now += timedelta(minutes=1)
        record = self.engine.run_once()
        self.assertFalse(self.db.fetch_all("SELECT * FROM reminders"))
        worker = StandbyAnnouncements(Mock(side_effect=[False, True]))
        self.addCleanup(worker.close)
        worker.client.claim = lambda: self.history.notification(self.now, "voice", "local")
        worker.client.report = lambda item, ok: self.history.report(
            self.now, item["notification_id"], "voice", "local", item["token"], ok)
        worker.play()
        self.assertIsNone(worker.client.claim())
        self.now += timedelta(minutes=1)
        worker.play()
        worker.speak.assert_called_with(record["spoken"])
        self.assertIsNone(worker.client.claim())
        self.assertEqual(self.db.fetch_one("SELECT state FROM briefing_delivery WHERE channel='voice'")["state"], "announced")
        visual = self.history.notification(self.now, "visual", "island")
        self.assertIn("Pending 0", visual["message"])
        self.assertTrue(self.history.report(self.now, record["id"], "visual", "island", visual["token"], True))
        self.assertTrue(self.history.dismiss(record["id"]))
        self.assertIsNone(self.history.notification(self.now, "visual"))

    def test_stale(self):
        self.now += timedelta(minutes=1)
        self.engine.run_once()
        self.now += timedelta(days=1)
        self.assertIsNone(self.history.notification(self.now, "voice", "a"))
        update_settings({"history_retention_days": 1}, self.db)
        self.engine.run_once()
        self.assertEqual(len(self.history.list()), 1)

    def test_commands(self):
        for text in ("Give me my daily briefing.", "Give me my morning briefing.",
                     "What's my agenda today?", "What are my priorities today?",
                     "Show today's briefing.", "Give me a quick briefing.", "Give me my developer briefing.",
                     "Give me my last briefing.", "Enable daily briefing.", "Disable daily briefing.",
                     "Set my daily briefing time to 9 AM."):
            self.assertTrue(handle_briefing_command(text, self.engine))
        self.assertEqual(settings().time, "09:00")
        self.assertFalse(settings().enabled)
        for text in ("show my tasks", "weather today", "remind me to write a briefing", "remember my briefing"):
            self.assertIsNone(match_command(text))

    def test_auth_validation(self):
        app = FastAPI()
        app.include_router(briefing_api.router)
        key = "x" * 40
        root = "/api/productivity/briefings"
        with patch.object(briefing_api, "scheduler", self.engine), patch.dict(os.environ, JARVIS_MEMORY_KEY=key):
            client = TestClient(app, client=("127.0.0.1", 1234))
            self.assertEqual(client.get(root + "/latest").status_code, 401)
            client.headers.update({"X-Memory-Key": key})
            self.assertEqual(TestClient(app).get(root + "/latest", headers=client.headers).status_code, 403)
            for body in ({"time": "26:00"}, {"timezone": "Bad/Zone"}, {"secret": "bad"}, {"enabled": "true"}):
                self.assertEqual(client.patch(root + "/settings", json=body).status_code, 422)
            self.assertEqual(client.post(root + "/generate").status_code, 200)
            for route in ("/settings", "/latest", "/history", "/status"):
                self.assertEqual(client.get(root + route).status_code, 200)


    def test_upgrade(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.db.path)) as conn:
            conn.executescript(database.SCHEMA.split("CREATE TABLE IF NOT EXISTS briefings")[0]
                               + "PRAGMA user_version=1;")
            conn.execute("INSERT INTO tasks(id,title,created_at,updated_at) VALUES('old','Keep','','')")
            conn.commit()
        self.assertEqual(self.engine.generate()["content"]["pending"], 1)
        self.assertEqual(self.db.fetch_one("PRAGMA user_version")["user_version"], 2)
        self.assertTrue(self.db.integrity_check()["success"])

    def test_card(self):
        with patch.dict(os.environ, QT_QPA_PLATFORM="offscreen"):
            from PySide6.QtWidgets import QApplication
            from desktop.dynamic_island_widget import DynamicIsland
            app = QApplication.instance() or QApplication([])
            with patch.object(DynamicIsland, "fetch_state", lambda self: None), patch(
                    "desktop.dynamic_island_widget.NotificationClient"):
                island = DynamicIsland()
                card = island.card
                try:
                    self.engine.generate("show")
                    item = self.history.notification(self.now, "visual")
                    card.display(item)
                    self.assertEqual(card.ack.text(), "Dismiss")
                    self.assertEqual(card.snooze.text(), "Open Briefing")
                    card.snooze.click()
                    self.assertIn("Research", card.detail.toPlainText())
                    card.display(item)
                    self.assertIn("Research", card.detail.toPlainText())
                    card.ack.click()
                    self.assertEqual(card.action[1], "acknowledge")
                finally:
                    card.stop()
                    island.close()
                    app.processEvents()

    def test_delivery_api(self):
        from core.productivity import productivity_api as api
        from core.productivity.notification_delivery import NotificationDeliveryManager
        app = FastAPI()
        app.include_router(api.router)
        key = "x" * 40
        root = "/api/productivity/notifications"
        self.now += timedelta(minutes=1)
        result = self.engine.run_once()
        with patch.dict(os.environ, JARVIS_MEMORY_KEY=key), patch.object(
                api, "delivery", NotificationDeliveryManager(self.db)), patch.object(
                api, "datetime") as clock, patch.object(api.hud_state, "status", "LISTENING"):
            clock.now.return_value = self.now
            client = TestClient(app, client=("127.0.0.1", 2222), headers={"X-Memory-Key": key})
            payload = dict(owner="test", channel="voice")
            self.assertIsNone(client.post(root + "/claim", json=payload).json()["notification"])
            api.hud_state.status = "STANDBY"
            item = client.post(root + "/claim", json=payload).json()["notification"]
            self.assertEqual(item["spoken"], result["spoken"])
            self.assertEqual(item["type"], "daily_briefing")
            endpoint = root + "/" + item["notification_id"] + "/delivery/success"
            self.assertEqual(client.post(endpoint, json=dict(payload, token=item["token"])).status_code, 200)
            self.assertIsNone(client.post(root + "/claim", json=payload).json()["notification"])

    def test_manual_suppression(self):
        update_settings({"manual_counts_as_daily": True}, self.db)
        self.engine.generate()
        self.now += timedelta(minutes=1)
        self.assertIsNone(self.engine.run_once())

    def test_location(self):
        from core.live_information import get_location
        with patch("core.live_information.requests.get") as request:
            request.return_value.json.return_value = {"results": [
                dict(name="Town", country="Other"),
                dict(name="Town", country="Example", admin1="East", latitude=2, longitude=3, timezone="UTC")]}
            self.assertEqual(get_location("Town, East, Example")["latitude"], 2)
            get_location.cache_clear()

    def test_disabled_during_generation(self):
        self.now += timedelta(minutes=1)
        self.weather.side_effect = lambda city: update_settings({"enabled": False}, self.db)
        self.assertIsNone(self.engine.run_once())
        self.assertEqual(self.history.list(), [])

    def test_overnight_generation(self):
        self.now = self.now.replace(hour=23, minute=59)
        original = self.engine.generator.generate

        def cross_midnight(c):
            result = original(c)
            self.now += timedelta(minutes=2)
            return result

        with patch.object(self.engine.generator, "generate", cross_midnight):
            self.assertIsNone(self.engine.run_once())
        self.assertEqual(self.history.list(), [])
        self.assertIsNone(self.engine.run_once())

    def test_voice_lease_recovery(self):
        self.now += timedelta(minutes=1)
        result = self.engine.run_once()
        item = self.history.notification(self.now, "voice", "a")
        self.assertIsNone(self.history.notification(self.now, "voice", "b"))
        self.now += timedelta(seconds=121)
        other = self.reopen().history
        recovered = other.notification(self.now, "voice", "b")
        self.assertFalse(other.report(self.now, result["id"], "voice", "a", item["token"], True))
        self.assertTrue(other.report(self.now, result["id"], "voice", "b", recovered["token"], True))

    def test_stop(self):
        self.engine.start()
        original = self.engine.thread
        self.engine.start()
        self.engine.stop()
        self.assertIs(original, self.engine.thread)
        self.assertFalse(original.is_alive())


if __name__ == "__main__":
    unittest.main()
