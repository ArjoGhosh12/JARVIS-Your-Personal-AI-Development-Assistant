import re
import time
from .filesystem_search import search, stats

COMMANDS = {
    "scan my laptop":"scan","refresh your filesystem knowledge":"scan",
    "pause filesystem monitoring":"pause","resume filesystem monitoring":"resume",
    "open filesystem dashboard":"open","show me my laptop folder structure":"open",
    "when did you last scan my laptop":"fs:last","how many files have you indexed":"fs:count"
}


def match(cmd):
    if cmd in COMMANDS:
        return COMMANDS[cmd]
    if (cmd.startswith(("find my ","find all my ","where is my latest ","where are my projects",
                        "what files did i create","which projects have i recently modified",
                        "show recently modified files","find folders containing ")) or
        re.match(r"(find|show) (all )?.*\b(files|projects|notebooks|folders|pdf|papers)\b",cmd)):
        return "fs:"+cmd


def handle(ws,q,state=None):
    if q=="last":
        return "Last completed scan "+time.ctime(ws.index.last) if ws.index.last else "No completed scan yet."
    if q=="count":
        return f"{stats(ws)['files']} files currently indexed."
    rows = search(ws,q,limit=6)
    if state is not None and len(rows)==1:
        item = rows[0]
        if item["category"]=="project":
            from core.context.project_resolver import catalog
            for key,project in catalog().items():
                if item["path"].casefold()==project["path"].casefold():
                    state.reference(key)
                    break
        elif not item["directory"] and item.get("fid"):
            state.files.append(item["fid"])
            state.focus = "file"
    if not rows:
        from .filesystem_context import locate
        if "project" in q or "website" in q:
            paths = locate(q,ws)
            if paths:
                return "Checking possible project folders. "+" | ".join(paths)
        return "No indexed matches. A scan may still be in progress."
    prefix = "Possible matches by file type. " if "papers" in q else ""
    return prefix+"; ".join(r["path"] for r in rows[:5])+(". More in the filesystem dashboard." if len(rows)>5 else "")

