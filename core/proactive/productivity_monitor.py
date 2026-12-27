from datetime import datetime, timezone
from core.productivity.database import productivity_db


def tasks(cfg, now, limit, db=productivity_db):
    if not db.settings["enabled"]:
        return []
    until = datetime.fromtimestamp(now+60*cfg["deadline_warning_minutes"],timezone.utc).isoformat()
    rows = db.fetch_all("""SELECT id,title,project,due_at,priority FROM tasks
        WHERE status IN ('pending','in_progress') AND
        ((due_at<=? AND (? OR due_at>=?)) OR (priority='urgent' AND ?))
        ORDER BY due_at IS NULL,due_at LIMIT ?""",
        (until,cfg["monitor_overdue_tasks"],datetime.fromtimestamp(now,timezone.utc).isoformat(),
         cfg["monitor_urgent_tasks"],limit))
    result = []
    for row in rows:
        due = row["due_at"]
        if due and due <= until and (cfg["monitor_overdue_tasks"] or datetime.fromisoformat(due).timestamp()>=now):
            kind = "overdue" if datetime.fromisoformat(due).timestamp()<now else "deadline"
        else:
            kind = "urgent"
        result.append((kind,row["id"],row))
    return result
