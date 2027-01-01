"""Local metadata only. A listing becomes deletion evidence only at EOF."""
import os
import sqlite3
import time
from pathlib import Path
from core.workspace.drive_monitor import BLOCK
from .file_classifier import classify

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL;
PRAGMA temp_store=FILE;
CREATE TABLE IF NOT EXISTS entries(
 id INTEGER PRIMARY KEY, key TEXT UNIQUE, path TEXT, parent TEXT, name TEXT,
 folded TEXT, ext TEXT, directory INTEGER, drive TEXT, fid TEXT, size INTEGER,
 created REAL, modified REAL, category TEXT, confidence REAL, project TEXT,
 status TEXT, observed REAL, generation INTEGER);
CREATE INDEX IF NOT EXISTS project_time ON entries(project,status,modified);
CREATE INDEX IF NOT EXISTS tree_page ON entries(parent,status,directory DESC,folded);
CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY,v REAL);
CREATE TABLE IF NOT EXISTS volumes(root TEXT PRIMARY KEY, drive TEXT, online INTEGER);
CREATE TEMP TABLE todo(path TEXT, key TEXT UNIQUE, deep INTEGER, priority INTEGER);
CREATE INDEX temp.priority ON todo(priority DESC);
"""
UPSERT = """INSERT INTO entries(key,path,parent,name,folded,ext,directory,drive,fid,size,
 created,modified,category,confidence,project,status,observed,generation)
 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'available',?,?)
 ON CONFLICT(key) DO UPDATE SET path=excluded.path,name=excluded.name,
 parent=excluded.parent,directory=excluded.directory,drive=excluded.drive,fid=excluded.fid,
 size=excluded.size,created=excluded.created,modified=excluded.modified,
 category=excluded.category,confidence=excluded.confidence,project=excluded.project,
 status='available',observed=excluded.observed,generation=excluded.generation"""


def key(path):
    return str(path).casefold()


def bounds(path):
    prefix = key(path).rstrip(os.sep)+os.sep
    return prefix,prefix[:-1]+chr(ord(os.sep)+1)


def permitted(p, exclusions):
    return not (p.name.startswith((".","$","~")) or p.suffix.lower() in {".pem",".key",".pfx",".kdbx"}
                or p.name.lower() in {"id_rsa","id_ed25519","credentials.json","passwords.txt"}
                or any(part.casefold() in BLOCK or part.casefold() in exclusions or
                       part.startswith((".","$")) for part in p.parts)
                or any(str(parent).casefold() in exclusions for parent in (p,*p.parents)))


class Index:
    def __init__(self,path):
        self.path = path
        path.parent.mkdir(parents=True,exist_ok=True)
        db = self.db = sqlite3.connect(path, check_same_thread=False)
        db.row_factory = sqlite3.Row
        db.executescript(SCHEMA)
        for column in ("parent","folded","ext","project","status","fid","modified","category","drive","created"):
            db.execute(f"CREATE INDEX IF NOT EXISTS by_{column} ON entries({column})")
        try:
            db.executescript("""
            CREATE VIRTUAL TABLE IF NOT EXISTS names USING fts5(folded,content='entries',content_rowid='id',tokenize='trigram');
            CREATE TRIGGER IF NOT EXISTS add_name AFTER INSERT ON entries BEGIN
              INSERT INTO names(rowid,folded) VALUES(new.id,new.folded); END;
            CREATE TRIGGER IF NOT EXISTS delete_name AFTER DELETE ON entries BEGIN
              INSERT INTO names(names,rowid,folded) VALUES('delete',old.id,old.folded); END;
            CREATE TRIGGER IF NOT EXISTS edit_name AFTER UPDATE OF folded ON entries WHEN old.folded<>new.folded BEGIN
              INSERT INTO names(names,rowid,folded) VALUES('delete',old.id,old.folded);
              INSERT INTO names(rowid,folded) VALUES(new.id,new.folded); END;
            """)
            self.fts = True
        except sqlite3.OperationalError:
            self.fts = False
        self.last = dict(db.execute("SELECT * FROM state")).get("last",0)
        if not db.execute("SELECT 1 FROM entries LIMIT 1").fetchone():
            self.last = 0
        self.generation = time.time_ns()

    def __bool__(self):
        return self.db.execute("SELECT 1 FROM todo LIMIT 1").fetchone() is not None

    def __len__(self):
        return self.db.execute("SELECT count(*) FROM todo").fetchone()[0]

    def schedule(self,path,deep,priority=False):
        self.db.execute("""INSERT INTO todo VALUES(?,?,?,?) ON CONFLICT(key)
                        DO UPDATE SET deep=max(deep,excluded.deep),path=excluded.path,priority=max(priority,excluded.priority)""",
                        (str(path),key(path),int(deep),int(priority)))

    def pop(self):
        row = self.db.execute("SELECT rowid,path,deep FROM todo ORDER BY priority DESC,rowid LIMIT 1").fetchone()
        if row:
            self.db.execute("DELETE FROM todo WHERE rowid=?",(row[0],))
            return Path(row[1]),row[2]

    def finish(self,started):
        self.last = time.time()
        self.db.executemany("INSERT OR REPLACE INTO state VALUES(?,?)",
                            [("last",self.last),("duration",self.last-started),("running",0)])

    def mark(self,p,status):
        self.db.execute("UPDATE entries SET status=? WHERE (key=? OR (key>=? AND key<?)) AND status!='deleted'",
                        (status,key(p),*bounds(p)))

    def row(self,p,s,directory,project,drive,root=False):
        kind,score = classify(p,directory)
        name = p.name or str(p)
        birth = getattr(s,"st_birthtime_ns",0)
        fid = f"{drive}:{s.st_ino}:{birth}" if s.st_ino else None
        return (key(p),str(p),None if root else key(p.parent),name,name.casefold(),
                p.suffix[1:].casefold(),int(directory),drive,fid,s.st_size,
                birth/1e9 or s.st_ctime,s.st_mtime,kind,score,project,time.time(),self.generation)

    def relocate(self,p,fid):
        if not fid:
            return
        old = self.db.execute("SELECT path FROM entries WHERE fid=? AND directory AND key<>?",
                              (fid,key(p))).fetchone()
        if not old:
            return
        src = Path(old[0])
        try:
            src.lstat()
            return
        except FileNotFoundError:
            if src.anchor != p.anchor:
                return
        except OSError:
            return
        if self.db.execute("SELECT 1 FROM entries WHERE key=? OR (key>=? AND key<?) LIMIT 1",
                           (key(p),*bounds(p))).fetchone():
            return
        self.db.execute("""UPDATE entries SET key=?||substr(key,?),path=?||substr(path,?),
                        parent=?||substr(parent,?),status='available' WHERE key>=? AND key<?""",
                        (key(p),len(key(src))+1,str(p),len(str(src))+1,key(p),len(key(src))+1,*bounds(src)))
        self.db.execute("DELETE FROM entries WHERE key=?",(key(src),))

    def verify(self,path,stamp):
        for r in self.db.execute("SELECT path FROM entries WHERE parent=? AND observed<? AND status!='deleted'",
                                 (key(path),stamp)):
            p = Path(r[0])
            try:
                p.lstat()
            except FileNotFoundError:
                if path.is_dir():
                    self.mark(p,"deleted")
            except OSError:
                self.mark(p,"inaccessible")

