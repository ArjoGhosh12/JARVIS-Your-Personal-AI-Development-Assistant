from pathlib import Path
from .filesystem_search import search, words


def locate(name,ws=None):
    if ws is None:
        from core.workspace.workspace_scheduler import workspace as ws
    if ws.index is None or ws.paused or not words(name):
        return []
    candidates = search(ws," ".join(words(name))+" folders",limit=5)
    paths = [r["path"] for r in candidates if r["directory"]]
    for p in paths:
        ws.hints.append(Path(p))
    if not paths:
        # Re-list a few known project parents, including newly created siblings.
        with ws.lock:
            parents = dict.fromkeys(Path(p["path"]).parent for p in ws.projects())
        for parent in list(parents)[:5]:
            if any(parent.is_relative_to(root) for root in ws.roots):
                ws.hints.append(parent)
    return paths

