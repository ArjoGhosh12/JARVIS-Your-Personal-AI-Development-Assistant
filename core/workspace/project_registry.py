import json
import sqlite3
from pathlib import Path
from .database import BASE, settings
from .project_fingerprint import identity
from .drive_monitor import allowed


def records():
    try:
        cfg = settings()
        path = BASE / cfg["database_path"]
        if not cfg["enabled"] or not path.is_file():
            return []
        db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True, timeout=.1)
        try:
            db.row_factory = sqlite3.Row
            option = db.execute("SELECT value FROM options WHERE key='exclude'").fetchone()
            from core.developer.discovery import load_settings
            excluded = {str(Path(v)).casefold() for v in cfg["discovery"]["excluded_directories"]+
                        load_settings()["excluded_directories"]}
            from .drive_monitor import config
            excluded -= {"datasets","weights","models","data","dataset","checkpoints"}
            excluded.update(str(Path(x)).casefold() for x in config()["exclusions"]["user_defined_paths"])
            if option:
                excluded.update(json.loads(option[0]))
            return [r for r in db.execute("SELECT * FROM projects") if not any(
                p.name.casefold() in excluded or str(p).casefold() in excluded
                for p in (Path(r["path"]),*Path(r["path"]).parents))]
        finally:
            db.close()
    except (OSError, ValueError, sqlite3.Error, KeyError):
        return []


def verified(r):
    try:
        path = Path(r["path"])
        return r["active"] and not r["missing"] and allowed(path,set()) and identity(path)==r["identity"]
    except OSError:
        return False


def lookup(name, automatic=False):
    matches = [r for r in records() if (automatic or r["registered"]) and name.casefold() in
               {str(x).casefold() for x in (r["name"],r["id"],r["registered"],r["custom"]) if x}]
    if not matches and automatic:
        from core.filesystem.filesystem_search import related
        matches = [r for r in records() if r["active"] and related(name,r["name"])]
    if not matches:
        return None
    if len(matches)>1:
        raise ValueError("Multiple workspace projects matched. "+" | ".join(r["name"] for r in matches[:6]))
    if not verified(matches[0]):
        raise ValueError("Ambiguous or unavailable workspace project")
    return Path(matches[0]["path"])


def stale(root):
    return any(r["stale"] and Path(r["path"])==root and r["active"] for r in records())


def indexed(root):
    try:
        path = BASE/settings()["database_path"]
        if not path.exists():
            return
        db = sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=.2)
        try:
            with db:
                db.execute("UPDATE projects SET stale=0 WHERE path=? AND identity=?",(str(root),identity(root)))
        finally:
            db.close()
    except (ValueError,OSError,sqlite3.Error):
        pass


def overlay(projects, automatic=False):
    for r in records():
        key = r["registered"]
        if key in projects:
            entry = projects[key]
            if entry.get("use_workspace_root"):
                continue
            if Path(entry["path"]) not in [Path(p) for p in [r["path"], *json.loads(r["previous"])]]:
                continue
            if verified(r):
                entry["path"] = r["path"]
            else:
                projects.pop(key)
        elif automatic and not key and r["active"] and not r["missing"]:
            projects[r["id"]] = dict(name=r["custom"] or r["name"], path=r["path"], automatic=True)
    return projects


def relocate(services):
    for r in records():
        if not r["registered"]:
            continue
        for item in services.get(r["registered"], {}).values():
            cwd = Path(item.get("cwd",""))
            for old in [*json.loads(r["previous"]),r["path"]]:
                if cwd.is_relative_to(old):
                    if not verified(r):
                        item["enabled"] = False
                    else:
                        item["cwd"] = str(Path(r["path"])/cwd.relative_to(old))
                    break
    return services

