from core.filesystem import filesystem_commands
import time
import webbrowser
from datetime import date, datetime, timedelta
from core.identity import strip_prefix
from .context_predictor import previous_solution

COMMANDS = {
    "what projects do i have":"list", "list my projects":"list","show my projects":"list",
    "discover all my projects":"scan","discover my projects":"scan",
    "which project am i working on":"active","what project am i working on":"active",
    "what technologies do i use most":"tech","what programming languages do i frequently use":"language",
    "what have you learned about my coding habits":"profile","show my developer profile":"profile",
    "which projects did i work on today":"today","which project was i working on yesterday":"yesterday",
    "show my development activity":"activity","have i encountered this error before":"error",
    "where is my latest project":"latest","refresh your workspace knowledge":"scan",
    "pause workspace monitoring":"pause","resume workspace monitoring":"resume",
    "forget this learned pattern":"forget","confirm forget this learned pattern":"confirm_forget","clear my development activity history":"clear",
    "confirm clear my development activity history":"confirm","open workspace dashboard":"open"
}


def match(text):
    cmd = " ".join(strip_prefix(text).casefold().rstrip("?.!").split())
    if cmd.startswith("which projects use ") and len(cmd)>19:
        return "use "+cmd[19:]
    return COMMANDS.get(cmd) or filesystem_commands.match(cmd)


def handle(cmd, ws, vision=None, state=None):
    if cmd=="open":
        webbrowser.open("http://127.0.0.1:8765/workspace")
        return "Opening workspace dashboard."
    if ws.db is None:
        return "Workspace monitoring is unavailable."
    if cmd.startswith("fs:"):
        return filesystem_commands.handle(ws,cmd[3:],state)
    with ws.lock:
        pending = ws.confirm.pop("clear",0)
        if cmd=="clear":
            ws.confirm["clear"] = time.monotonic()+30
            return "To erase activity, event history and solution links, say confirm clear my development activity history within thirty seconds."
        if cmd=="confirm":
            if pending>time.monotonic():
                ws.change("clear",confirm=True)
                return "Development history cleared."
            return "No current deletion request."
        if cmd in {"pause","resume","scan"}:
            return ws.change(cmd)
        if cmd in {"forget","confirm_forget"}:
            target = ws.confirm.pop("pattern" if cmd=="forget" else "forget",None)
            if not target or time.monotonic()>target[0]:
                return "Select a specific pattern in the workspace dashboard."
            _,kind,value = target
            if cmd=="forget":
                ws.confirm["forget"] = time.monotonic()+30,kind,value
                return f"Forget {kind} {value}? Say confirm forget this learned pattern within thirty seconds."
            ws.change("forget",value,kind,confirm=True)
            return "Pattern dismissed."
        projects = list(ws.projects())
        if cmd in {"active","latest","list"} or cmd.startswith("use "):
            if cmd=="active":
                projects = [p for p in projects if ws.current and p["id"]==ws.current[0]]
            elif cmd=="latest":
                projects = projects[:1]
            elif cmd.startswith("use "):
                projects = [p for p in projects if any(cmd[4:]==v.casefold()
                            for v in p["languages"]+p["frameworks"]+p["tools"])]
            if state is not None:
                rows = [dict(p,category="project",directory=True) for p in projects[:6]]
                filesystem_commands.remember_results(state,rows,"workspace")
            if cmd=="active":
                return projects[0]["name"] if projects else "No active editor project identified."
            if cmd=="latest":
                return projects[0]["path"] if projects else "No projects discovered yet."
            return ", ".join(p["name"] for p in projects) or "No matching projects."
        if cmd in {"today","yesterday","activity"}:
            day = date.today()-timedelta(days=int(cmd=="yesterday"))
            names = {p["id"]:p["name"] for p in projects}
            rows = ws.db.execute("SELECT project,end,seconds FROM sessions WHERE seconds>0 ORDER BY end DESC")
            totals = {}
            for pid,end,seconds in rows:
                if pid in names and (cmd=="activity" or datetime.fromtimestamp(end).date()==day):
                    totals[pid] = totals.get(pid,0)+seconds
            return ", ".join(f"{names[k]} {int(v)} seconds" for k,v in totals.items()) or "No recorded activity."
        if cmd=="error":
            return previous_solution(ws,vision)
        from .developer_profile import developer_profile
        learned = developer_profile(ws,{p["id"]:p["name"] for p in projects})
        patterns = [p for p in learned if cmd=="profile" or p["kind"]==cmd or
                    cmd=="tech" and p["kind"] in {"language","framework","editor"}]
        ws.confirm.pop("pattern",None)
        if len(patterns)==1 and patterns[0]["origin"]=="inferred":
            ws.confirm["pattern"] = time.monotonic()+60,patterns[0]["kind"],patterns[0]["value"]
        return ", ".join(f"{p['kind']} {p['value']} ({p['origin']}, {p['count']})"
                         for p in patterns[:8]) or "No established patterns yet."

