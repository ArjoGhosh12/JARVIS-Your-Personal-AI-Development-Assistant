"""Resolve names to registry keys. Metadata is evidence, never an executable instruction."""
import json
import os
import re
import time
from datetime import date, timedelta, datetime
from difflib import SequenceMatcher
from itertools import islice
from pathlib import Path

from core import project_manager as pm
from core.workspace import project_registry
from core.workspace.drive_monitor import allowed
from core.workspace.project_fingerprint import identity
from core.workspace.project_detector import detect
from core.filesystem.filesystem_context import locate
from core.filesystem.filesystem_search import search
from .session_context import CFG

OPTIONS = CFG["entity_resolution"]


def terms(s):
    s = re.sub(r"\bweb\s*site\b","website",s.casefold())
    return [t for t in re.findall(r"[^\W_]+",s) if t not in
            {"my","a","the","personal","website","site","project","repository","repo","please"}]


def score(query,label):
    a,b = terms(query),terms(label)
    x,y = "".join(a),"".join(b)
    if not x or not y:
        return 0
    if x==y:
        return 1
    if all(t in b for t in a) or len(x)>=5 and x in y:
        return .94
    if OPTIONS["fuzzy_matching"] and len(x)>=5:
        return .96*max(SequenceMatcher(None,x,v).ratio() for v in [y,*b])
    return 0


def catalog():
    projects = {k:dict(v,labels=[k,v.get("name",k),Path(v["path"]).name,*v.get("aliases",[])],tech=[])
                for k,v in pm.load_projects(automatic=True).items() if v.get("path")}
    for row in project_registry.records():
        key = row["registered"] or row["id"]
        if not row["active"] or row["missing"]:
            continue
        if key not in projects:
            # A previously configured workspace can outlive its manual entry.
            # Keep its discovery ID and labels without inheriting service overrides.
            if not project_registry.verified(row):
                continue
            key = row["id"]
            name = row["custom"] or row["name"]
            projects[key] = dict(name=name,path=row["path"],automatic=True,tech=[],
                                 labels=[name,Path(row["path"]).name,row["registered"] or name])
        item = projects[key]
        info = json.loads(row["info"])
        item["labels"].extend([row["name"],row["custom"] or "",*info.get("package_labels",[])])
        item["labels"].extend(Path(path).name for path in json.loads(row["previous"])[-3:])
        item["tech"] = info["frameworks"]+info["languages"]+info["tools"]
        item["identity"] = row["identity"]
        item["pid"] = row["id"]
    # Recover descriptive aliases when an old configured name was extended on disk.
    # Keep the verified registry key. No service permissions transfer to the new folder.
    for key,item in list(projects.items()):
        old = Path(item["path"])
        if item.get("automatic") or len(terms(old.name))<3 or old.exists():
            continue
        for candidate in projects.values():
            new = Path(candidate["path"])
            if (new.parent==old.parent and new!=old and
                    terms(new.name)[:len(terms(old.name))]==terms(old.name)):
                candidate["labels"].extend(item["labels"])
    return projects


def valid(item):
    try:
        path = Path(item["path"])
        return path.is_absolute() and path.is_dir() and allowed(path,set()) and (
            not item.get("identity") or identity(path)==item["identity"])
    except OSError:
        return False


def search_project_key(row, items):
    """Bind a displayed project or directory to exactly one current catalog entry."""
    if not row["directory"]:
        return None
    path = Path(row["path"])
    matches = []
    for key,item in items.items():
        if Path(item["path"]) != path or not valid(item):
            continue
        # Index entry IDs and workspace project IDs are separate namespaces.
        if row.get("fid"):
            if row["fid"] != item.get("identity"):
                continue
        elif row.get("id") != item.get("pid"):
            continue
        matches.append(key)
    return matches[0] if len(matches)==1 else None


def rank(query,items):
    scores = {k:max(score(query,s) for s in v["labels"]) for k,v in items.items()}
    scores = {k:v for k,v in scores.items() if v>=OPTIONS["minimum_match_score"] and valid(items[k])}
    best = max(scores.values(),default=0)
    return [k for k in sorted(scores,key=scores.get,reverse=True)
            if best-scores[k]<=OPTIONS["ambiguity_margin"]]


def targeted(ws,query,items):
    """Inspect at most five plausible directories, using the workspace detector and registry."""
    if ws.db is None or ws.index is None or ws.paused or not terms(query):
        return
    candidates = {Path(p) for p in locate(query,ws)}
    parents = dict.fromkeys(Path(item["path"]).parent for item in items.values())
    deadline = time.monotonic()+.45
    for folder in list(parents)[:8]:
        if len(candidates)>=5 or time.monotonic()>deadline:
            break
        try:
            if not any(folder.is_relative_to(root) for root in ws.roots) or not allowed(folder,ws.excluded):
                continue
            with os.scandir(folder) as it:
                for entry in islice(it,300):
                    if entry.is_dir(follow_symlinks=False) and score(query,entry.name)>=OPTIONS["minimum_match_score"]:
                        candidates.add(Path(entry.path))
        except OSError:
            continue
    for path in list(candidates)[:5]:
        if time.monotonic()>deadline:
            break
        try:
            if not any(path.is_relative_to(root) for root in ws.roots) or not allowed(path,ws.excluded):
                continue
            before = identity(path)
            with os.scandir(path) as it:
                files = {e.name.casefold():Path(e.path) for e in islice(it,512)
                         if e.name==".git" or e.name.casefold() not in ws.excluded
                         and e.path.casefold() not in ws.excluded}
            info = detect(path,files,ws.excluded,ws.cfg["project_intelligence"])
            if info and identity(path)==before:
                with ws.lock,ws.db:
                    if not ws.paused:
                        ws.register(path,info,before)
                        ws.hints.append(path)
        except OSError:
            continue


def resolve(query,state,ws,items):
    state.emit("PROJECT_RESOLUTION_STARTED","shared_resolver")
    keys = _matches(query,state,ws,items)
    keys = [k for k in dict.fromkeys(keys) if k in items and valid(items[k])]
    active = state.active_project or {}
    if active.get("key") in keys and state.focus!="search":
        keys.sort(key=lambda k:k!=active["key"])
        state.emit("ACTIVE_PROJECT_RETRIEVED","verified_identity")
    if len(keys)>1:
        state.emit("PROJECT_RESOLUTION_AMBIGUOUS","registry","multiple_candidates")
    if keys:
        state.emit("CONTEXT_ENTITY_MATCH","recent" if keys[0]==active.get("key") else "registry")
    state.emit("PROJECT_RESOLUTION_COMPLETED","shared_resolver","matched" if keys else "unavailable")
    return keys


def _matches(query,state,ws,items):
    if query in items and valid(items[query]):
        return [query]
    if query in {"current project","my current project","active project","its","this","that one","this project","this repository","my repository","my project","the repository","my repo","the repo"}:
        query = "it"
    if query in {"it","that","that one","that project","this project","the same project","the project","this one"}:
        if state.focus=="search":
            # Keep the displayed order. Ordinals must refer to those same rows.
            keys = [search_project_key(row,items) for row in state.search_results]
            return keys if all(keys) else []
        active = state.active_project
        if active and active["key"] in items:
            key = active["key"]
            if active.get("identity") and active["identity"]!=items[key].get("identity"):
                return []
            if valid(items[key]):
                state.active_project.update(path=items[key]["path"],name=items[key]["name"])
                return [key]
        if state.projects and query!="this project":
            return list(state.projects)[-1:]
        if ws.current:
            return [k for k,v in items.items() if v.get("pid")==ws.current[0]]
        return list(state.projects)[-1:]
    if query in {"the previous project","previous project","my previous project"}:
        return list(state.projects)[-2:-1]
    if query in {"the other one","the other project","other one","other project"}:
        others = [k for k in state.alternatives if not state.projects or k!=state.projects[-1]]
        return others or list(state.projects)[-2:-1]
    if query in {"my latest project","latest project","the latest project"}:
        if ws.index is None:
            return []
        ids = {p["id"] for p in search(ws,"latest project")}
        return [k for k,v in items.items() if v.get("pid") in ids]
    if query in {"the project i opened yesterday","the one i opened yesterday"}:
        if ws.db is None:
            return []
        today = datetime.combine(date.today(),datetime.min.time())
        with ws.lock:
            ids = {r[0] for r in ws.db.execute("SELECT DISTINCT project FROM events WHERE kind='opened' AND at>=? AND at<?",
                                              ((today-timedelta(days=1)).timestamp(),today.timestamp()))}
        return [k for k,v in items.items() if v.get("pid",k) in ids]
    if "using " in query:
        tech = pm.normalize(query.split("using ",1)[1])
        return [k for k,v in items.items() if tech in {pm.normalize(t) for t in v["tech"]}]
    if not terms(query):
        return []
    token = pm.normalize(query)
    alias = state.aliases.get(token)
    if ws.db is not None:
        with ws.lock:
            row = ws.db.execute("SELECT value FROM options WHERE key=?",("alias."+token,)).fetchone()
        if row:
            alias = row[0]
    matches = rank(query,items)
    if not matches and state.active_project and len(terms(query))>1:
        # A spoken qualifier can differ from the folder name. Require a
        # distinctive shared word, and keep competing projects visible.
        words = {t for t in terms(query) if len(t)>=5}
        related = [k for k,v in items.items() if any(words.intersection(terms(label))
                   for label in v["labels"]) and valid(v)]
        if state.active_project["key"] in related:
            matches = related
    if alias in items and valid(items[alias]) and alias not in matches:
        matches.insert(0,alias)
    if not matches and ws.index is not None and not ws.paused:
        # Resolve stale paths by volume/file ID, never by a similar remote or manifest alone.
        from core.filesystem.filesystem_search import reader
        with reader(ws) as db:
            for k,item in items.items():
                if not item.get("identity") or not any(score(query,t)>=.85 for t in item["labels"]):
                    continue
                row = db.execute("SELECT path FROM entries WHERE fid=? AND directory AND status='available' LIMIT 1",
                                 (item["identity"],)).fetchone()
                if row and not ws.paused:
                    path = Path(row[0])
                    if path.is_dir() and allowed(path,ws.excluded) and identity(path)==item["identity"]:
                        ws.hints.append(path)
                        targeted(ws,path.name,items)
                        break
    if not matches and CFG["knowledge_retrieval"]["targeted_discovery_on_miss"]:
        targeted(ws,query,items)
        items.clear()
        items.update(catalog())
        matches = rank(query,items)
    return matches



def verified_project(reference, *, state=None, ws=None):
    """Resolve a name, workspace ID, catalog record or absolute directory to one live record."""
    from .session_context import current, Session
    if ws is None:
        from core.workspace.workspace_scheduler import workspace as ws
    state = state or current.get() or Session()
    items = catalog()
    record = reference if isinstance(reference,dict) else {}
    value = str(record.get("key") or record.get("id") or record.get("pid") or record.get("path") or reference)
    path = Path(value)
    if path.is_absolute():
        keys = [k for k,v in items.items() if Path(v["path"])==path and valid(v)]
        if not keys and ws.index is not None and not ws.paused:
            targeted(ws,path.name,items)
            items = catalog()
            keys = [k for k,v in items.items() if Path(v["path"])==path and valid(v)]
    else:
        keys = [k for k,v in items.items() if v.get("pid")==value and valid(v)]
        if not keys:
            keys = resolve(value.casefold() if value not in items else value,state,ws,items)
    if len(keys)!=1:
        raise ValueError("Multiple verified projects matched." if keys else "No verified project matched.")
    key = keys[0]
    item = items[key]
    if record.get("path") and Path(record["path"])!=Path(item["path"]) or (
            record.get("identity") and record["identity"]!=item.get("identity")):
        raise ValueError("Project identity changed.")
    return key,item
