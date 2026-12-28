from core import identity as brand
import re
import time

COMMANDS = ("what needs my attention","check my system health","show proactive recommendations",
            "are there any development problems","what should i work on next",
            "enable proactive monitoring","disable proactive monitoring","show my recent alerts",
            "dismiss this recommendation")


def match(text):
    text = re.sub(brand.PREFIX, "", " ".join(text.lower().split()).rstrip(".!?"))
    return text if text in COMMANDS else None


def handle(cmd, s):
    if not s.ready:
        return "Intelligence is unavailable."
    if cmd in COMMANDS[5:7]:
        return ("Monitoring setting saved." if s.authorize("configure",dict(enabled=cmd==COMMANDS[5]))
                else "Monitoring change declined or expired.")
    if cmd == COMMANDS[8]:
        if s.focus and s.focus[1]>time.monotonic() and s.authorize("dismiss",dict(nid=s.focus[0])):
            s.focus = None
            return "Recommendation dismissed."
        return "No current recommendation was dismissed."
    if cmd == COMMANDS[2]:
        from desktop.productivity import open_productivity
        if open_productivity("intelligence"):
            return "Opening Intelligence."
    if cmd == COMMANDS[7]:
        from .rule_engine import RULES
        rows = s.db.rows("SELECT type,status FROM events ORDER BY timestamp DESC LIMIT 4")
        return ". ".join(RULES[r["type"]][0]+", "+r["status"] for r in rows) or "No recent alerts."
    if not s.cfg["enabled"]:
        return "Proactive monitoring is disabled."
    if cmd == COMMANDS[1]:
        from .system_monitor import sample
        data = sample()
        return ". ".join(k+" "+(str(data[k])+" percent" if data.get(k) is not None else "unavailable")
                         for k in ("cpu","ram","disk","battery"))
    rows = s.engine.active()
    if cmd == COMMANDS[3]:
        rows = [r for r in rows if r["source"] in ("git","services") or r["evidence"].get("project")]
    if cmd == COMMANDS[4]:
        rows = sorted(rows,key=lambda r:r["source"]!="tasks")[:1]
    s.focus = None
    if not rows:
        return "No current recommendations." + (" Some monitors are unavailable." if s.errors else "")
    row = rows[0]
    s.focus = (row["id"],time.monotonic()+90)
    detail = row["evidence"].get("title") or row["evidence"].get("project","")
    return f'{len(rows)} requiring attention. {row["explanation"]}. {detail}. {row["suggested_action"]}'
