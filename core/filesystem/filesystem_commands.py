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
    if state is not None:
        state.intent = "filesystem_search"
        remember_results(state,rows,"filesystem_search")
    if not rows:
        from .filesystem_context import locate
        if "project" in q or "website" in q:
            paths = locate(q,ws)
            if paths:
                return "Checking possible project folders. "+" | ".join(paths)
        return "No indexed matches. A scan may still be in progress."
    prefix = "Possible matches by file type. " if "papers" in q else ""
    return prefix+"; ".join(r["path"] for r in rows[:5])+(". More in the filesystem dashboard." if len(rows)>5 else "")


def remember_results(state,rows,tool):
    state.search_results = tuple({k:r[k] for k in ("path","category","directory","fid","modified","id") if k in r}
                                 for r in rows[:6])
    state.result(tool,"search",count=len(rows))
    if len(rows)==1:
        select_result(state,0)


def select_result(state,index):
    from pathlib import Path
    from core.context.project_resolver import catalog, search_project_key
    from core.workspace.project_fingerprint import identity
    item = state.search_results[index]
    path = Path(item["path"])
    if item["directory"]:
        items = catalog()
        key = search_project_key(item,items)
        return key is not None and state.activate(key,items[key],state.entities["search"]["tool"])
    if not item["directory"] and item.get("fid") and path.is_file() and identity(path)==item["fid"]:
        state.files.append(item["fid"])
        state.result("filesystem_search","file",path=str(path),name=path.name,type=path.suffix,
                     modified=item.get("modified"),fid=item["fid"])
        return True
    return False
