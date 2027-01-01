import json
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]


def settings():
    return json.loads((BASE/"config/workspace_settings.json").read_text(encoding="utf8"))


def connect(path):
    path.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(path, timeout=2, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS projects(
        id TEXT PRIMARY KEY, identity TEXT UNIQUE, path TEXT, name TEXT, registered TEXT,
        info TEXT, previous TEXT DEFAULT '[]', created REAL, seen REAL, missing REAL,
        active INTEGER DEFAULT 1, stale INTEGER DEFAULT 0, custom TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS current_path ON projects(lower(path)) WHERE active=1;
    CREATE TABLE IF NOT EXISTS events(at REAL, kind TEXT, project TEXT);
    CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, project TEXT, editor TEXT,
        start REAL, end REAL, seconds REAL, info TEXT, switched TEXT);
    CREATE INDEX IF NOT EXISTS recent ON sessions(end);
    CREATE TABLE IF NOT EXISTS options(key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE IF NOT EXISTS preferences(kind TEXT, value TEXT, state TEXT, PRIMARY KEY(kind,value));
    CREATE TABLE IF NOT EXISTS solutions(id INTEGER PRIMARY KEY, project TEXT, category TEXT,
        memory TEXT, at REAL);
    CREATE VIEW IF NOT EXISTS edges AS
        SELECT p.id source,'PROJECT_USES_LANGUAGE' relation,j.value target FROM projects p,json_each(info,'$.languages') j WHERE active
        UNION ALL SELECT p.id,'PROJECT_USES_FRAMEWORK',j.value FROM projects p,json_each(info,'$.frameworks') j WHERE active
        UNION ALL SELECT p.id,'PROJECT_USES_TOOL',j.value FROM projects p,json_each(info,'$.tools') j WHERE active
        UNION ALL SELECT project,'PROJECT_HAS_SESSION','session '||id FROM sessions
        UNION ALL SELECT switched,'PROJECT_RELATED_TO_PROJECT',project FROM sessions WHERE switched IS NOT NULL
        UNION ALL SELECT category,'ERROR_ASSOCIATED_WITH_PROJECT',project FROM solutions
        UNION ALL SELECT 'memory '||memory,'SOLUTION_ADDRESSES_ERROR',category FROM solutions;
    """)
    return db

