from core.vision.error_analyzer import evidence
from .workspace_tools import memory


def previous_solution(ws, vision):
    if not ws.cfg["predictions"]["enabled"] or not ws.cfg["predictions"]["suggest_previous_solutions"]:
        return "Solution suggestions are disabled."
    ctx = vision.context.value if vision else None
    category = evidence(ctx.ocr.get("text",""))[1] if ctx else ""
    if not category:
        return "Diagnose the error with screen awareness first."
    key = ctx.window.get("project")
    ids = [r[0] for r in ws.db.execute("SELECT id FROM projects WHERE active AND (registered=? OR id=?)",(key,key))]
    visible = {p["id"] for p in ws.projects()}
    ids = [pid for pid in ids if pid in visible]
    if not ids and not key and ws.current and ws.current[0] in visible:
        ids = [ws.current[0]]
    for pid in ids:
        for row in ws.db.execute("SELECT memory FROM solutions WHERE project=? AND category=? ORDER BY at DESC LIMIT 5",(pid,category)):
            if memory(row[0]):
                return f"Similar {category} issue. Review solution memory {row[0]} locally."
    return "No linked solution for this project and error category."
