import re
import subprocess
import time
from pathlib import Path
from itertools import islice
from core.project_manager import load_projects, get_project_path
from core.developer.discovery import load_settings, is_excluded, EXCLUDED_DIRECTORIES
from core.developer.git_manager import tracked_changes
from core.developer.server_manager import server_manager, LOG_DIR
from core.developer.log_analyzer import analyze_development_errors


def registered():
    settings = load_settings()
    excluded = EXCLUDED_DIRECTORIES | set(settings["excluded_directories"])
    result = {}
    for name,project in islice(load_projects().items(), 12):
        try:
            raw = Path(project["path"]).expanduser()
            if not raw.is_absolute() or raw.anchor.startswith(chr(92)*2):
                continue
            if any(is_excluded(p,excluded) for p in (raw,*raw.parents)):
                continue
            path = get_project_path(project)
            if path == Path.home() or path.parent == path:
                continue
            if not any(is_excluded(p,excluded) for p in (path,*path.parents)):
                result[name] = path
        except (OSError,KeyError,ValueError):
            continue
    return result


def changes(projects, failures=None):
    for name,path in projects.items():
        git = path/".git"
        try:
            if not git.is_dir() or git.is_symlink() or getattr(git,"is_junction",lambda:False)():
                continue
            if tracked_changes(path):
                yield "git",name,dict(project=name,tracked_changes=True)
        except (OSError, subprocess.SubprocessError):
            if failures is not None:
                failures.add(name)


def recent_log(project, service, now):
    path = LOG_DIR / f"{project}_{service}.log"
    try:
        return (not path.is_symlink() and path.resolve().parent == LOG_DIR.resolve()
                and path.is_file() and 0 <= now-path.stat().st_mtime < 3600)
    except OSError:
        return False


def services(projects, cfg, manager=server_manager, analyze=analyze_development_errors,
             clock=time.time, failures=None):
    if not manager.lock.acquire(timeout=0.2):
        raise TimeoutError("Server manager busy")
    try:
        managed = dict(manager.processes)
    finally:
        manager.lock.release()
    remaining = 12
    for project,entries in manager.load_config().items():
        if project not in projects:
            continue
        for service,params in entries.items():
            key = project+"/"+service
            entry = managed.get(key)
            if not entry and not params.get("enabled"):
                continue
            if not re.fullmatch(r"[\w .-]+/[\w .-]+",key):
                continue
            remaining -= 1
            if remaining < 0:
                return
            info = dict(project=project,service=service)
            try:
                code = entry["process"].poll() if entry else None
                port = (entry or params).get("port")
                if cfg["monitor_managed_servers"]:
                    if code is not None:
                        yield "server",key,dict(info,exit_code=code)
                    elif port and not manager.port_is_open(port):
                        yield "service",key,dict(info,port=port)
                if cfg["monitor_development_errors"] and recent_log(project,service,clock()):
                    report = analyze(project,service)
                    if report.get("success") is False:
                        raise OSError("Log unavailable")
                    if report.get("errors_detected",0) >= 2:
                        yield "errors",key,dict(info,error_lines=report["errors_detected"])
            except (OSError, ValueError, TypeError, OverflowError):
                if failures is not None:
                    failures.add(key)
