from core import identity as brand
import re

from .briefing_scheduler import scheduler
from .briefing_settings import update_settings


def match_command(text):
    text = " ".join(text.casefold().strip().rstrip(".?!").replace("\u2019", "'").split())
    text = re.sub(brand.PREFIX, "", text)
    match = re.fullmatch(r"(?:give me|show|read)(?: my| a| the)?(?: (daily|morning|quick|developer|last|today's))? briefing", text)
    if match:
        mode = match[1] or "daily"
        if mode == "last":
            return mode
        return "show" if text.startswith("show") else mode
    if text in ("what's my agenda today", "what is my agenda today", "what are my priorities today"):
        return "agenda" if "agenda" in text else "priorities"
    change = re.fullmatch(r"(enable|disable) (?:my )?daily briefing", text)
    if change:
        return change[1]
    if re.fullmatch(r"set (?:my )?daily briefing time to .+", text):
        return "time " + text.split(" to ", 1)[1]
    return None


def handle_briefing_command(text, engine=scheduler):
    mode = match_command(text)
    if not mode:
        return None
    if mode == "last":
        rows = engine.history.list(1)
        return rows[0]["spoken"] if rows else "I have no previous briefing, sir."
    if mode in ("enable", "disable"):
        update_settings({"enabled": mode == "enable"}, engine.history.db)
        return f"Daily briefing {mode}d, sir."
    if mode in ("daily", "morning", "quick", "developer", "show", "today's", "agenda", "priorities"):
        return engine.generate(mode)["spoken"]
    mode = mode.removeprefix("time ").replace(".", "")
    match = re.fullmatch(r"(\d{1,2})(?::([0-5]\d))? *(am|pm)?", mode)
    if match:
        hour = int(match[1])
        if (match[3] and 1 <= hour <= 12) or (not match[3] and hour <= 23):
            if match[3]:
                hour = hour % 12 + (12 if match[3] == "pm" else 0)
            value = f"{hour:02}:{match[2] or '00'}"
            update_settings({"time": value}, engine.history.db)
            return f"Daily briefing set for {value}, sir."
    return "Please specify a valid briefing time, sir."
