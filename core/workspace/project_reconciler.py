import json
import time
import uuid
from pathlib import Path
from .project_fingerprint import identity, absent
from .drive_monitor import allowed


class Registry:
    def register(self, path, info, key):
        db, now = self.db, time.time()
        encoded = json.dumps(info, sort_keys=True)
        row = db.execute("SELECT * FROM projects WHERE identity=?", (key,)).fetchone()
        if db.execute("SELECT 1 FROM projects WHERE lower(path)=lower(?) AND active AND identity<>?",
                      (str(path),key)).fetchone():
            return
        if row:
            pid = row["id"]
            previous = json.loads(row["previous"])
            moved = str(path) != row["path"]
            if moved and not self.discovery["detect_project_moves" if Path(row["path"]).parent!=path.parent else "detect_project_renames"]:
                return
            if moved and Path(row["path"]) != path and not absent(row["path"], self.roots):
                return
            # Avoid resurrecting a recycled filesystem ID after archival.
            if not row["active"] and json.loads(row["info"])["fingerprint"] != info["fingerprint"]:
                return
            if moved:
                previous.append(row["path"])
            kind = "moved" if moved else "restored" if not row["active"] else "technology changed"
            changed = moved or encoded != row["info"] or not row["active"]
            db.execute("""UPDATE projects SET path=?,name=?,previous=?,seen=?,active=1,missing=NULL,
                        info=?,stale=max(stale,?) WHERE id=?""",
                       (str(path),path.name,json.dumps(previous),now,encoded,int(changed),pid))
            if not changed:
                return
        else:
            manual = next((k for k,v in self.manual.items() if Path(v["path"]) == path), None)
            if manual and db.execute("SELECT 1 FROM projects WHERE registered=?", (manual,)).fetchone():
                manual = None
            if not manual and not self.discovery["automatic_registration"]:
                return
            pid = "ws"+uuid.uuid4().hex
            kind = "discovered"
            db.execute("""INSERT INTO projects(id,identity,path,name,registered,info,created,seen)
                        VALUES(?,?,?,?,?,?,?,?)""",(pid,key,str(path),path.name,manual,encoded,now,now))
        db.execute("INSERT INTO events VALUES(?,?,?)",(now,kind,pid))

    def reconcile(self):
        now = time.time()
        with self.lock, self.db:
            for r in self.db.execute("SELECT * FROM projects WHERE active").fetchall():
                path = Path(r["path"])
                try:
                    if (path.name.casefold() in self.excluded or str(path).casefold() in self.excluded
                            or not any(path.is_relative_to(root) for root in self.roots)
                            or not any(root.is_dir() and path.is_relative_to(root) and str(root.stat().st_dev)==r["identity"].split(":")[0] for root in self.roots)):
                        continue
                    ancestor = path.parent
                    while not ancestor.exists() and ancestor.parent != ancestor:
                        ancestor = ancestor.parent
                    if not allowed(ancestor,self.excluded):
                        continue
                    gone = absent(path,self.roots)
                    if not gone:
                        if not allowed(path,self.excluded):
                            continue
                        if identity(path) == r["identity"]:
                            if r["missing"] is not None:
                                self.db.execute("UPDATE projects SET missing=NULL WHERE id=?",(r["id"],))
                            continue
                        if not any(path.is_relative_to(root) and root.is_dir() for root in self.roots):
                            continue
                    if r["missing"] is None:
                        self.db.execute("UPDATE projects SET missing=? WHERE id=?", (now,r["id"]))
                    elif (self.discovery["remove_deleted_projects_from_active_registry"] and
                          now-r["missing"] >= self.discovery["deletion_grace_period_seconds"]):
                        self.db.execute("UPDATE projects SET active=0,stale=1 WHERE id=?", (r["id"],))
                        self.db.execute("INSERT INTO events VALUES(?,?,?)",(now,"archived",r["id"]))
                except OSError:
                    continue
            self.prune(now)

