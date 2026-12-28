from core import identity as brand
import re
import webbrowser

from core.productivity.database import load_productivity_settings
from desktop.process_manager import BASE_URL


def destination(text):
    command = " ".join(text.casefold().strip().rstrip(".!?").split())
    command = re.sub(brand.PREFIX, "", command)
    name = re.fullmatch(r"(open|show)(?: my| the)? (.+)", command)
    if name:
        # Preserve the existing 'show my daily briefing' generation command.
        if name[1] == "show" and name[2] == "daily briefing":
            return None
        return {"productivity dashboard": "overview", "task manager": "tasks",
                "reminder centre": "reminders", "reminder center": "reminders",
                "productivity analytics": "analytics", "daily briefing": "briefing"}.get(name[2])


def open_productivity(page="overview"):
    settings = load_productivity_settings()
    config = settings["dashboard"]
    return (settings["enabled"] and config["enabled"] and config["enable_desktop_integration"]
            and webbrowser.open(BASE_URL + "/productivity#" + page, new=0))
