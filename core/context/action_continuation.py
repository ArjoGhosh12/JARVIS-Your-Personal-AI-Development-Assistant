"""Local execution and approved service continuations."""
import os
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from core import project_manager
from core.developer.server_manager import server_manager
from core.vision.error_analyzer import evidence
from .project_resolver import valid

TOOLS = {"start":"start_development_service","stop":"stop_development_service",
         "errors":"read_development_logs"}


def reply(text):
    return {"reply":text,"private":True}


def chrome(config):
    url = config.get("url","")
    parts = urlsplit(url)
    if (parts.scheme not in ("http","https") or parts.hostname not in {"localhost","127.0.0.1","::1"}
            or not parts.port or parts.port!=config.get("port") or not server_manager.port_is_open(parts.port)):
        return {"success":False,"message":"The configured local website isn't responding."}
    for variable in ("PROGRAMFILES","PROGRAMFILES(X86)","LOCALAPPDATA"):
        if not os.getenv(variable):
            continue
        exe = Path(os.environ[variable])/"Google/Chrome/Application/chrome.exe"
        if exe.is_file():
            subprocess.Popen([str(exe),"--new-tab",url],shell=False)
            return {"success":True,"message":"Opened the local website in Chrome."}
    return {"success":False,"message":"I couldn't locate Chrome."}


def services(key,action):
    config = server_manager.load_config()
    configured = next((v for k,v in config.items() if k.casefold()==key.casefold()),{})
    if server_manager.temporary(key):
        configured = {"local-dev":server_manager.temporary(key)}
    names = [k for k,v in configured.items() if v.get("enabled") and
             (action!="open" or v.get("url"))]
    if action=="stop":
        running = {s["name"].casefold() for s in server_manager.status() if s["running"]}
        names = [n for n in names if f"{key}/{n}".casefold() in running]
    return names


def finish(state,action,key,app,service,result):
    if isinstance(result,dict) and result.get("success") is False:
        message = result.get("message") or result.get("error") or "Operation failed."
        state.results.append((action,key,"failed",str(message)[:200]))
        return reply(str(message)[:300])
    if action=="errors":
        if not isinstance(result,str):
            return reply("I couldn't verify the log result.")
        hits = []
        for line in result.splitlines():
            _,kind,hint = evidence(line)
            if kind:
                hits.append((kind,hint))
        state.errors = tuple(hits[-10:])
        message = ", ".join(f"{i}. {kind}" for i,(kind,_) in enumerate(state.errors,1))
        message = message or "No recognized errors in the recent log lines."
    elif isinstance(result,str):
        message = result
    else:
        message = result.get("message") or ("Opened the configured website." if result.get("success") else "Unable to verify the result.")
    state.success(action,key,app,service)
    if action in ("start","stop"):
        state.errors = ()
    if action=="stop":
        state.service = None
    return reply(message)


def launch_file(state,ws):
    if not state.files or ws.index is None:
        return reply("Which indexed file should I open?")
    from core.filesystem.filesystem_search import reader
    from core.filesystem.filesystem_index import permitted
    from core.workspace.drive_monitor import allowed, plain
    from core.workspace.project_fingerprint import identity
    with reader(ws) as db:
        rows = db.execute("SELECT path FROM entries WHERE fid=? AND status='available' AND NOT directory LIMIT 2",
                          (state.files[-1],)).fetchall()
    if len(rows)!=1:
        return reply("I couldn't verify a unique file at its current location.")
    p = Path(rows[0][0])
    if not p.is_file() or not (permitted(p,ws.excluded) and allowed(p.parent,ws.excluded) and plain(p) and
            p.is_file() and identity(p)==state.files[-1]):
        return reply("That file changed or is unavailable.")
    subprocess.Popen([project_manager.find_vscode(),"--new-window",str(p)],shell=False)
    state.focus = "file"
    state.apps.append("vscode")
    state.last = ("file",state.files[-1],"vscode","")
    state.results.append(state.last)
    return reply(f"Opened {p.name} in VS Code.")


def execute(state,ws,plan,items,service,run,approve):
    action,key,app = plan.action,plan.project,plan.application
    item = items.get(key)
    if not item or not valid(item):
        return reply("I can't verify that project's current location. Please refresh discovery.")
    if action=="open" and app in ("vscode","explorer"):
        tool = "open_project" if app=="vscode" else "open_project_folder"
        result = run(tool,{"name":key})
        response = finish(state,action,key,app,"",result)
        if isinstance(result,str) and ws.db is not None:
            import sqlite3
            import time
            try:
                with ws.lock,ws.db:
                    ws.db.execute("INSERT INTO events VALUES(?,?,?)",(time.time(),"opened",item.get("pid",key)))
            except sqlite3.Error:
                response["reply"] += " I couldn't save the opening event."
        return response
    names = services(key,action)
    if action=="start" and (not names or server_manager.temporary(key)) and item.get("automatic"):
        preview = server_manager.preview(key,Path(item["path"]))
        if preview:
            if server_manager.port_is_open(preview["port"]):
                return reply("The proposed port is already occupied. I won't start a second server.")
            return approve(TOOLS[action],dict(project=key,service="local-dev"),action,item,preview)
    if not names:
        reason = "No running managed service" if action=="stop" else "No enabled managed service"
        return reply(f"{reason} for {item['name']}.")
    if not service and state.service and state.service[0]==key and state.service[1] in names:
        service = state.service[1]
    if not service and len(names)==1:
        service = names[0]
    if service not in names:
        plan.services = tuple(names)
        state.pending = plan
        return reply("Which service? "+", ".join(names))
    args = dict(project=key,service=service)
    if action in TOOLS:
        if action=="errors":
            state.errors = ()
        return approve(TOOLS[action],args,action,item)
    if not any(r["name"].casefold()==f"{key}/{service}".casefold() and r["running"] and r["port_open"]
               for r in server_manager.status()):
        return reply("The managed website isn't ready. Check its status before opening it.")
    result = chrome(server_manager.get_service(key,service)[2]) if app=="chrome" else run("open_development_website",args)
    return finish(state,action,key,app,service,result)

