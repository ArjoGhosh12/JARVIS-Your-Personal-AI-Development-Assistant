import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from core.productivity import (database, dashboard_api, dashboard_service, productivity_api,
                               briefing_api, briefing_generator)
from core.productivity.briefing_scheduler import BriefingScheduler
from core.productivity.reminder_scheduler import ReminderScheduler
from core.productivity.notification_manager import NotificationManager
from desktop.productivity import destination

BASE = "/api/productivity/"
D = BASE + "dashboard/"


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        config = root / "settings.json"
        config.write_bytes(database.CONFIG_PATH.read_bytes())
        self.use(patch.object(database, "CONFIG_PATH", config))
        self.use(patch.dict(os.environ, JARVIS_MEMORY_KEY="x"*40))
        self.db = database.ProductivityDatabase(root/"fixture.db")
        service = dashboard_service.Dashboard(self.db)
        engine = BriefingScheduler(self.db)
        self.use(patch.object(dashboard_service,"scheduler",engine))
        self.use(patch.object(briefing_api,"scheduler",engine))
        self.use(patch.object(productivity_api,"delivery",service.delivery))
        self.use(patch.object(productivity_api,"notification_manager",NotificationManager(self.db)))
        for name in ("get_weather","get_weather_forecast","search_news","health","projects"):
            self.use(patch.object(briefing_generator,name,side_effect=TimeoutError))
        self.app = app = FastAPI()
        for module in (dashboard_api, briefing_api, productivity_api):
            app.include_router(module.router)
        app.dependency_overrides[dashboard_api.service] = lambda: service
        self.client = TestClient(app,client=("127.0.0.1",1234),headers={"X-Memory-Key":"x"*40})
        self.now = datetime.now(timezone.utc).replace(microsecond=123456)
        self.future = (self.now+timedelta(days=2)).isoformat()

    def use(self,p):
        self.addCleanup(p.stop)
        p.start()

    def task(self,title="Work"):
        response = self.client.post(D+"tasks",json=dict(title=title,due_at=self.future,priority="high"))
        self.assertEqual(response.status_code,201,response.text)
        return D+"tasks/"+response.json()["task_id"]

    def test_auth(self):
        self.assertEqual(TestClient(self.app).get(D+"overview").status_code,403)
        self.client.headers.clear()
        self.assertEqual(self.client.get(D+"overview").status_code,401)
        self.assertEqual(self.client.post(D+"tasks",json={"title":"x"}).status_code,401)
        self.assertFalse(self.db.fetch_all("SELECT * FROM tasks"))

    def test_links(self):
        for action in ("complete","cancel"):
            url = self.task()
            for op in ("start","pause","deadline"):
                self.assertTrue(self.client.post(url+"/"+op).is_success)
            earlier = (self.now+timedelta(minutes=10)).isoformat()
            self.assertEqual(self.client.put(url,json=dict(title="Bad",due_at=earlier)).status_code,400)
            self.assertEqual(self.db.fetch_one("SELECT title FROM tasks WHERE status='pending'")["title"],"Work")
            stamp = self.now+timedelta(days=4)
            self.assertTrue(self.client.put(url,json=dict(title="Edited",due_at=stamp.isoformat())).is_success)
            row = self.db.fetch_one("SELECT * FROM reminders WHERE status='pending'")
            self.assertEqual(datetime.fromisoformat(row["scheduled_at"]),stamp-timedelta(minutes=30))
            self.assertEqual(self.client.post(url+"/"+action).json()["cancelled_reminders"],1)

    def test_overview_analytics(self):
        url = self.task()
        self.task("Active")
        self.client.post(url+"/complete")
        view = self.client.get(D+"overview").json()
        self.assertEqual(view["tasks"]["active"],1)
        self.assertEqual(view["counts"]["deadlines"],1)
        for days in (7,30,90):
            data = self.client.get(D+"analytics?days="+str(days)).json()
            self.assertEqual(data["rate"],50)
            self.assertEqual(sum(x["completed"] for x in data["daily"].values()),1)
            self.assertEqual(len(data["daily"]),days)
            self.assertEqual(data["priorities"],{"high":1})

    def test_calendar(self):
        url = D+"calendar"
        self.assertEqual(self.client.get(url+"?start=2026-01-01&end=2026-05-01").status_code,422)
        self.recurring()
        start = self.now.date()+timedelta(days=3)
        data = self.client.get(url,params=dict(start=start,end=start+timedelta(days=7))).json()
        self.assertEqual(len([x for x in data if x["kind"]=="reminders"]),7)

    def recurring(self):
        return self.client.post(D+"reminders",json=dict(title="Water",expression="every day at 7 am")).json()["reminder_id"]

    def test_delivery(self):
        rid = self.recurring()
        self.db.execute("UPDATE reminders SET scheduled_at=?",((self.now-timedelta(minutes=1)).isoformat(),))
        self.assertEqual(ReminderScheduler(self.db).run_once()["queued"],1)
        def reminder():
            return self.db.fetch_one("SELECT recurrence, scheduled_at FROM reminders WHERE id=?",(rid,))
        initial = reminder()
        data = self.client.get(D+"records/notifications").json()["items"][0]
        self.assertEqual(data["voice_delivery_status"],"queued")
        url = BASE+"notifications/"+data["notification_id"]
        self.assertTrue(self.client.post(url+"/snooze?minutes=10").is_success)
        self.assertEqual(initial,reminder())
        self.assertTrue(self.client.post(url+"/acknowledge").is_success)
        self.assertEqual(self.client.get(url+"/status").json()["notification_status"],"acknowledged")

    def test_reminder(self):
        result = self.client.post(D+"reminders",json=dict(title="Call",scheduled_at=self.future))
        url = D+"reminders/"+result.json()["reminder_id"]
        stamp = (self.now+timedelta(days=3)).isoformat()
        self.assertTrue(self.client.put(url,json=dict(title="Later",scheduled_at=stamp)).is_success)
        self.assertEqual(self.db.fetch_one("SELECT scheduled_at FROM reminders")["scheduled_at"],stamp)
        self.assertTrue(self.client.post(url+"/cancel").is_success)

    def test_briefings_and_config(self):
        self.assertTrue(self.client.post(BASE+"briefings/generate").is_success)
        records = self.client.get(BASE+"briefings/history").json()
        self.assertEqual(records[0]["content"]["sources"]["weather"]["status"],"unavailable")
        settings = self.client.get(D+"settings").json()["dashboard"]
        settings["default_page"]="analytics"
        self.assertTrue(self.client.put(D+"settings",json=settings).is_success)
        self.assertEqual(database.load_productivity_settings()["dashboard"]["default_page"],"analytics")
        settings["database_path"]="bad"
        self.assertEqual(self.client.put(D+"settings",json=settings).status_code,422)

    def test_validation_and_filter(self):
        for title in ("Work A","Work B","Rest"):
            self.task(title)
        url = D+"records/tasks"
        data = self.client.get(url+"?limit=1&q=work&offset=1").json()
        self.assertEqual((len(data["items"]),data["total"]),(1,2))
        self.assertEqual(self.client.get(url+"?limit=101").status_code,422)
        self.assertEqual(self.client.post(D+"tasks",json={"title":" "}).status_code,422)
        self.assertEqual(destination("Open my daily briefing."),"briefing")
        self.assertIsNone(destination("Show my daily briefing"))
        self.assertEqual(destination("Hey Jarvis, show my task manager."),"tasks")

    def test_upgrade(self):
        self.task()
        self.db.execute("PRAGMA user_version=1")
        reopened = database.ProductivityDatabase(self.db.path)
        self.assertEqual(dashboard_service.Dashboard(reopened).analytics(7)["priorities"],{"high":1})
        self.assertEqual(reopened.fetch_one("PRAGMA user_version")["user_version"],database.SCHEMA_VERSION)


if __name__ == "__main__":
    unittest.main()
