import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from .execution_policy import BASE_DIR, CFG, require


class Store:
    def __init__(self, path=None):
        self.path = Path(path or BASE_DIR / CFG["database_path"])
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS engineering_sessions(
                id TEXT PRIMARY KEY, updated REAL, state TEXT, project TEXT, objective TEXT, body TEXT)""")

    def save(self, task):
        task["updated"] = time.time()
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO engineering_sessions VALUES(?,?,?,?,?,?)",
                       (task["id"], task["updated"], task["state"], task["project"],
                        task["objective"], json.dumps(task)))

    def get(self, key):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT body FROM engineering_sessions WHERE id=?", (key,)).fetchone()
            require(row, "Unknown session")
            return json.loads(row[0])

    def sessions(self, recovery=False):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            suffix = ("WHERE state NOT IN ('Failed','Cancelled','Completed','Rolled back')" if recovery
                      else "ORDER BY updated DESC LIMIT 60")
            return [dict(row) for row in db.execute(
                "SELECT id,updated,state,project,objective FROM engineering_sessions "+suffix)]
