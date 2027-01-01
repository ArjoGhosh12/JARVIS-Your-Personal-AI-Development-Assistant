"""Cooperative directory visits driven only by the workspace scheduler."""
import os
import stat
import time
from pathlib import Path
from core.workspace.drive_monitor import allowed
from core.workspace.project_detector import detect
from core.workspace.project_fingerprint import identity
from core.workspace.technology_detector import MARKERS, LANG
from .filesystem_index import key, permitted, UPSERT

SUFFIXES = tuple("."+s for s in (*LANG,"ipynb","sln","csproj"))
SIGNALS = MARKERS | {"src","tests","test","include","lib","docs","readme.md","next-env.d.ts","pages","app"}


def visit(ws,path,deep):
    idx = ws.index
    db = idx.db
    if not allowed(path,ws.excluded) or not path.is_dir():
        idx.mark(path,"excluded")
        return
    root = next((r for r in ws.roots if path.is_relative_to(r)),None)
    if root is None:
        return
    drive = str(root.stat().st_dev)
    before = identity(path)
    files = {}
    stamp = time.time()
    rows = []
    inherited = db.execute("SELECT project FROM entries WHERE key=?",(key(path.parent),)).fetchone()
    parent = inherited[0] if inherited else None
    old = db.execute("SELECT project FROM entries WHERE key=?",(key(path),)).fetchone()
    previous = old[0] if old else parent
    with os.scandir(path) as items:
        for i,e in enumerate(items):
            if i and i % ws.fs["scanning"]["batch_size"] == 0:
                db.executemany(UPSERT,rows)
                rows.clear()
                yield
            n = e.name.casefold()
            p = Path(e.path)
            if n == ".git":
                if str(p).casefold() not in ws.custom_exclusions:
                    files[n] = p
                continue
            if not permitted(p,ws.excluded):
                if db.execute("SELECT 1 FROM entries WHERE key=? AND status='available'",(key(p),)).fetchone():
                    idx.mark(p,"excluded")
                continue
            try:
                s = e.stat(follow_symlinks=False)
                if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&(1024|4096):
                    idx.mark(p,"excluded")
                    continue
                directory = stat.S_ISDIR(s.st_mode)
                if not s.st_ino:
                    s = p.stat(follow_symlinks=False)
                if directory:
                    if (p/"pyvenv.cfg").exists() or (p/"conda-meta").is_dir():
                        idx.mark(p,"excluded")
                        continue
                if n in SIGNALS or not directory and n.endswith(SUFFIXES):
                    files[n] = p
                if directory:
                    prior = db.execute("SELECT path,status,fid FROM entries WHERE key=?",(key(p),)).fetchone()
                    fid = f"{drive}:{s.st_ino}:{getattr(s,'st_birthtime_ns',0)}"
                    changed = not prior or tuple(prior)!=(str(p),"available",fid)
                    if changed:
                        idx.relocate(p,fid)
                    if deep or changed:
                        idx.schedule(p,True)
                    if prior and not changed:
                        continue
                row = idx.row(p,s,directory,previous,drive)
                if not deep and row[12]=="source" and previous and ws.current and ws.current[0]==previous:
                    old_file = db.execute("SELECT modified FROM entries WHERE key=? AND status='available'",(key(p),)).fetchone()
                    if old_file and old_file[0]!=s.st_mtime and abs(stamp-s.st_mtime)<60:
                        ws.record_edit(previous)
                rows.append(row)
            except OSError:
                ws.failures += 1
                idx.mark(p,"inaccessible")
    db.executemany(UPSERT,rows)
    if identity(path)!=before or str(root.stat().st_dev)!=drive:
        raise OSError("Location changed during listing")
    info = detect(path,files,ws.excluded,ws.cfg["project_intelligence"])
    if info and parent and path.name.casefold()=="src" and all(
            n.endswith((".cu",".ipynb")) for n in info["markers"]):
        info = None
    with ws.lock,ws.db:
        if ws.paused:
            return
        if info:
            ws.register(path,info,before)
        match = ws.db.execute("SELECT id FROM projects WHERE identity=? AND active",(before,)).fetchone()
        project = match[0] if match else parent
    db.execute(UPSERT,idx.row(path,path.stat(),True,project,drive,path==root))
    if match:
        db.execute("UPDATE entries SET category='project',confidence=? WHERE key=?",
                   (info["confidence"] if info else .5,key(path)))
    if project != previous:
        db.execute("UPDATE entries SET project=? WHERE parent=? AND NOT directory",(project,key(path)))
        if not deep:
            for child in db.execute("SELECT path FROM entries WHERE parent=? AND directory AND status='available'",(key(path),)):
                idx.schedule(Path(child[0]),True)
    idx.verify(path,stamp)

