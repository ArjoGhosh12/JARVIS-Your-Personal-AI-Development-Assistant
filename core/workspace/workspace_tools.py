import json
import time
from collections import Counter
from pathlib import Path

from .behaviour_learner import KINDS
from .developer_profile import developer_profile
from .development_sessions import activity
from .knowledge_graph import edges
from .recommendation_engine import suggestions
from .preference_learner import correct
from core.vision.error_analyzer import RULES


def memory(mid):
    from core.memory.memory_manager import memory_manager
    return memory_manager.get_memory(mid,track_access=False).get("memory")


class Tools:
    def projects(self):
        for r in self.db.execute("SELECT * FROM projects WHERE active ORDER BY created DESC"):
            path = Path(r["path"])
            if any(p.name.casefold() in self.excluded or str(p).casefold() in self.excluded
                   for p in (path,*path.parents)):
                continue
            yield dict(id=r["id"],name=r["custom"] or r["registered"] or r["name"],
                       path=r["path"],created=r["created"],seen=r["seen"],missing=r["missing"],
                       stale=bool(r["stale"]),automatic=not r["registered"],**json.loads(r["info"]))

    def active_registered(self):
        with self.lock:
            if self.current and self.db is not None:
                row = self.db.execute("SELECT registered FROM projects WHERE id=? AND active",(self.current[0],)).fetchone()
                if row:
                    return row[0]

    def snapshot(self):
        with self.lock:
            projects = list(self.projects())
            names = {p["id"]:p["name"] for p in projects}
            patterns = developer_profile(self,names)
            timeline,usage = activity(self.db,projects,names)
            active = self.current[0] if self.current else None
            graph = edges(self.db,self.cfg["knowledge_graph"],names,patterns)
            tips = suggestions(self.cfg["predictions"], timeline, names.get(active), patterns)
            events = [dict(at=t,kind=k,project=names.get(pid,"Archived or excluded"))
                      for t,k,pid in self.db.execute("SELECT * FROM events ORDER BY at DESC LIMIT 60")]
            return dict(projects=projects,active=names.get(active),patterns=patterns,graph=graph,
                        recommendations=tips,usage=usage,events=events,timeline=timeline[:150],
                        distribution={k:Counter(v for p in projects for v in p[k]) for k in ("languages","frameworks")},
                        excluded=sorted(self.excluded),paused=self.paused,days=self.days,
                        learning=self.cfg["behaviour_learning"]["enabled"],categories=[r[1] for r in RULES],
                        diagnostics=dict(status="paused" if self.paused else self.status,visited=self.visited,
                                         watches=len(self.watcher.handles),pending=len(self.watcher.pending),
                                         queued=len(self.queue),overflow=self.watcher.dropped,failures=self.failures,**self.metrics))

    def change(self, action, value="", kind="", project="", confirm=False, replacement=""):
        with self.lock,self.db:
            def option(key,v):
                self.db.execute("INSERT OR REPLACE INTO options VALUES(?,?)",(key,str(v)))
            if action=="target":
                p = Path(value)
                from core.filesystem.filesystem_index import permitted
                if not p.is_absolute() or not any(p.is_relative_to(r) for r in self.roots) or not permitted(p,self.excluded):
                    raise ValueError()
                self.targets.append(p)
                return "Folder queued."
            if action in ("delete_index","rebuild") and confirm:
                self.reset = action
                return "Index operation queued."
            if action=="scan":
                self.refresh.set()
                return "Scan queued."
            if action in {"pause","resume"}:
                self.paused = action=="pause"
                self.current = None
                option("paused",int(self.paused))
                self.refresh.set()
                return "Monitoring paused." if self.paused else "Monitoring resumed."
            if action=="retention" and confirm is True:
                if not 1<=int(value)<=365:
                    raise ValueError()
                self.days = int(value)
                option("days",self.days)
                self.prune(time.time())
            elif action=="exclude":
                p = Path(value)
                if not p.is_absolute() or ".." in p.parts:
                    raise ValueError()
                self.excluded.add(str(p).casefold())
                self.custom_exclusions.add(str(p).casefold())
                self.watcher.recent.clear()
                self.errors.clear()
                option("exclude",json.dumps(sorted(self.custom_exclusions)))
                self.current = None
                self.refresh.set()
            elif action=="learning":
                if value not in ("0","1"):
                    raise ValueError()
                option("learning",value)
                self.cfg["behaviour_learning"]["enabled"] = value=="1"
            elif action=="clear" and confirm is True:
                self.confirm.clear()
                self.current = None
                for table in ("sessions","events","solutions"):
                    self.db.execute("DELETE FROM "+table)
            elif action=="rename" and value.strip():
                self.db.execute("UPDATE projects SET custom=? WHERE id=?",(value.strip(),project))
            elif action=="link":
                if (not self.cfg["knowledge_graph"]["connect_authorized_error_solutions"] or project not in {p["id"] for p in self.projects()} or kind not in {r[1] for r in RULES}
                        or not memory(value)):
                    raise ValueError()
                self.db.execute("INSERT INTO solutions(project,category,memory,at) VALUES(?,?,?,?)",
                                (project,kind,value,time.time()))
            elif action in {"forget","correct"} and kind in KINDS and value and confirm is True:
                correct(self.db,kind,value,replacement.strip() if action=="correct" else "")
            else:
                raise ValueError()
            return "Workspace updated."

