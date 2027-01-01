"""Local query planning. No document text or remote model calls."""
import difflib
import re
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
import os
import stat
from .filesystem_index import permitted
from .file_classifier import TYPES, LANG

STOP = set("the a an my all me where which have are is find show personal website site projects project files file folders folder recently modified latest what did i create today related to containing in".split())
CATEGORIES = set(TYPES.values()) | {"directory","project"}


def words(q):
    return [s for s in re.findall(r"[^\W_]+",q.casefold()) if s not in STOP]


def related(q,name):
    tokens = words(q)
    return bool(tokens) and all(t in name.casefold() for t in tokens)


def reader(ws):
    db = sqlite3.connect(ws.index.path.as_uri()+"?mode=ro",uri=True,timeout=.2)
    db.row_factory = sqlite3.Row
    return closing(db)


def stats(ws):
    with reader(ws) as db:
        counts = dict(db.execute("SELECT directory,count(*) FROM entries WHERE status='available' GROUP BY directory"))
        state = dict(db.execute("SELECT * FROM state"))
        drives = [dict(r) for r in db.execute("SELECT * FROM volumes")]
        size = db.execute("PRAGMA page_count").fetchone()[0]*db.execute("PRAGMA page_size").fetchone()[0]
    return dict(files=counts.get(0,0),directories=counts.get(1,0),drives=drives,
                last=state.get("last"),duration=state.get("duration"),next=ws.due,
                running=ws.full_scan,bytes=size,fts=ws.index.fts,
                inaccessible=list(ws.errors.copy()),events=list(ws.watcher.recent.copy()),
                watch_errors=ws.watcher.failed)


def search(ws,q="",parent=None,offset=0,limit=50):
    q = q.strip().casefold()
    tokens = words(q)
    recent = "recent" in q or "latest" in q
    projects = bool(re.search(r"\bprojects?\b",q)) or "website" in q
    if projects and parent is None:
        with ws.lock:
            candidates = [p for p in ws.projects() if not p["missing"] and
                          all(t in " ".join([p["name"],Path(p["path"]).name,*p["languages"],
                              *p["tools"],*p["frameworks"]]).casefold() for t in tokens)]
        with reader(ws) as db:
            for p in candidates:
                p.update(category="project",directory=True,modified=db.execute(
                    "SELECT max(modified) FROM entries WHERE project=? AND status='available'",(p["id"],)).fetchone()[0] or 0)
        if recent:
            from datetime import timedelta
            cutoff = (datetime.now()-timedelta(days=30)).timestamp() if "recent" in q else 0
            candidates = [p for p in candidates if p["modified"]>cutoff]
        candidates.sort(key=lambda p:-p["modified"] if recent else p["name"].casefold())
        if candidates or not tokens or "website" not in q:
            if "latest" in q and candidates:
                candidates = [p for p in candidates if p["modified"]==candidates[0]["modified"]]
            return candidates[offset:offset+limit]
    filters = ["status='available'"]
    params = []
    order = "directory DESC,folded,id"
    if parent is not None:
        filters.append("parent IS ?")
        params.append(parent.casefold() or None)
    if "today" in q:
        filters.append("created>=?")
        params.append(datetime.now().replace(hour=0,minute=0,second=0,microsecond=0).timestamp())
    if recent:
        order = "modified DESC,id"
        if "recent" in q:
            filters.append("modified>=?")
            params.append(datetime.now().timestamp()-30*86400)
    if "machine learning models" in q:
        tokens = ["model"]
    if "research papers" in q or "academic documents" in q:
        filters.append("ext IN ('pdf','tex','ris','bib','nbib')")
        tokens = []
    containing = "folders containing" in q
    if containing:
        tokens = [t for t in tokens if t!="containing"]
    elif re.search(r"\b(folders?|directories)\b",q):
        filters.append("directory=1")
    elif re.search(r"\bfiles?\b",q):
        filters.append("directory=0")
    terms = []
    for t in tokens:
        if t in ("jupyter","notebooks","notebook"):
            filters.append("ext='ipynb'")
        elif t=="cuda":
            filters.append("ext IN ('cu','cuh')")
        elif t.rstrip("s") in CATEGORIES:
            filters.append("category=?")
            params.append(t.rstrip("s"))
        elif t=="python":
            filters.append("ext IN ('py','pyw')")
        elif t in TYPES or t in LANG or t in ("pdf","txt") or q=="."+t:
            filters.append("ext=?")
            params.append(t)
        else:
            terms.append(t)
    base = list(filters)
    args = list(params)
    for term in terms:
        if ws.index.fts and len(term)>=3:
            filters.append("id IN (SELECT rowid FROM names WHERE names MATCH ?)")
            params.append('"'+term+'"')
        else:
            filters.append("instr(folded,?)")
            params.append(term)
    if containing:
        filters = ["status='available' AND key IN (SELECT parent FROM entries WHERE "+" AND ".join(filters)+")"]
        terms = []
    with reader(ws) as db:
        def fetch(parts,values):
            sql = "SELECT * FROM entries WHERE "+" AND ".join(parts)+" ORDER BY "+order+" LIMIT ? OFFSET ?"
            return [dict(r) for r in db.execute(sql,(*values,limit,offset)) if
                    permitted(Path(r["path"]),ws.excluded)]
        if not recent and q:
            order = "(folded=?) DESC,"+order
            params.append(q)
        rows = fetch(filters,params)
        if not rows and terms and not offset:
            order = "modified DESC"
            rows = fetch(base+["instr(key,?)" for t in terms],args+terms)
            if not rows and len(terms)==1 and len(terms[0])>=4:
                term = terms[0]
                pool = db.execute("SELECT * FROM entries WHERE "+" AND ".join(base)+
                                  " AND folded>=? AND folded<? LIMIT 500",( *args,term[:1],term[:1]+chr(0x10ffff)))
                rows = [dict(r) for r in pool if permitted(Path(r["path"]),ws.excluded) and
                        difflib.SequenceMatcher(None,term,Path(r["folded"]).stem).ratio()>=.72][:limit]
        return rows



def contains(ws,entry_id,path,phrase):
    """Explicit one-file authorization. Never return document text or persist queries."""
    from core.workspace.drive_monitor import allowed, plain
    with reader(ws) as db:
        item = db.execute("""SELECT path,fid FROM entries WHERE id=? AND path=?
                          AND status='available' AND NOT directory AND ext IN ('txt','md','tex')""",
                          (entry_id,path)).fetchone()
    if not item or not phrase.strip():
        raise ValueError()
    p = Path(item["path"])
    if not permitted(p,ws.excluded) or not allowed(p.parent,ws.excluded) or not plain(p):
        raise ValueError()
    with p.open("rb") as stream:
        s = os.fstat(stream.fileno())
        fid = f"{s.st_dev}:{s.st_ino}:{getattr(s,'st_birthtime_ns',0)}"
        if (not s.st_ino or fid!=item["fid"] or s.st_nlink!=1 or not stat.S_ISREG(s.st_mode)
                or s.st_size>1048576):
            raise ValueError()
        return phrase.casefold() in stream.read(1048576).decode("utf-8-sig").casefold()
