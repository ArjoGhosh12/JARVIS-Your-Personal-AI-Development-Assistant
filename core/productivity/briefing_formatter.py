"""Local presentation only. Keep provider URLs in the dashboard."""
from datetime import datetime
import re


def clean(text):
    text = re.sub(r"(?i)(?:\w+://|www\.)\S+|\b[\w.-]+\.[a-z]{2,}\b\S*", "", text)
    text = re.sub(r"\{.*?\}|\[.*?\]", "", text, flags=re.S)
    return " ".join(re.sub(r"[^\w\s.,'!?%-]|_", " ", text).split())


def brief_time(value):
    return datetime.fromisoformat(value).strftime("%I:%M %p").lstrip("0")


def dashboard(data):
    sources = data["sources"]
    values = {k: v.get("data") for k, v in sources.items()}
    tasks = values.get("tasks")
    reminders = values.get("reminders")
    weather = values.get("weather")
    summary = (f"{weather['city']}, {weather['condition']}, {weather['temperature']} degrees Celsius"
               if weather else "Weather unavailable" if "weather" in sources else "")
    return dict(**data, weather_summary=summary,
                pending=tasks["pending"] if tasks else None,
                overdue=len(tasks["overdue"]) if tasks else None,
                reminders=len(reminders) if reminders is not None else None,
                highest_priority=tasks["highest"]["title"] if tasks and tasks["highest"] else None)


def spoken(view, config, mode="daily"):
    values = {k: v.get("data") for k, v in view["sources"].items()}
    lines = [view["greeting"]]
    if mode != "developer":
        lines.append(datetime.fromisoformat(view["generated_at"]).strftime("It's %A, %B %d."))
        tasks = values.get("tasks")
        if tasks:
            lines.append(f"You have {view['pending']} active tasks, {view['overdue']} overdue.")
            for task in tasks["priorities"][:config.maximum_spoken_tasks]:
                label = "Overdue" if task in tasks["overdue"] else task["priority"] + " priority"
                due = task["due_at"]
                deadline = ""
                if due and task not in tasks["overdue"]:
                    day = "today" if due.startswith(view["local_date"]) else datetime.fromisoformat(due).strftime("%B %d")
                    deadline = f", due {day} at {brief_time(due)}"
                lines.append(f"{label}, {' '.join(clean(task['title']).split()[:10])}{deadline}.")
        elif "tasks" in values:
            lines.append("Tasks are unavailable.")
        reminders = values.get("reminders")
        if reminders is not None:
            active = [r for r in reminders if r["status"] in ("pending", "processing")]
            lines.append(f"You have {len(active)} reminders remaining today.")
            for row in active[:config.maximum_spoken_reminders]:
                lines.append(f"At {brief_time(row['scheduled_at'])}, {' '.join(clean(row['title']).split()[:10])}.")
        elif "reminders" in values:
            lines.append("Reminders are unavailable.")
        if view["weather_summary"]:
            lines.append(view["weather_summary"] + ".")
        forecast = (values.get("forecast") or {}).get("forecast")
        if forecast:
            high = forecast[0].get("maximum_temperature")
            if high is not None:
                lines.append(f"Today's high is {high} degrees.")
    if mode not in ("quick", "agenda", "priorities"):
        system = values.get("system")
        if system:
            lines.append(f"CPU usage is {system['cpu_percent']} percent and memory is {system['ram_percent']} percent.")
            if mode == "developer":
                for key in ("battery", "disk"):
                    percent = system.get(key + "_percent")
                    if percent is not None:
                        lines.append(f"{key.title()} is at {percent} percent.")
        services = values.get("projects")
        if services is not None:
            lines.append(f"{sum(s['running'] for s in services)} of {len(services)} managed services are running.")
            if mode == "developer":
                from core.workspace.project_registry import records
                count = sum(1 for r in records() if r["active"] and not r["missing"])
                if count:
                    lines.append(f"{count} available workspace projects.")
                lines.extend(s["name"] + (" is running." if s["running"] else " is stopped.") for s in services)
        if mode != "developer" and values.get("statistics"):
            stats = values["statistics"]
            lines.append(f"You've completed {stats['completed']} tasks overall.")
        if values.get("news"):
            lines.append("In technology news, " + values["news"][0]["title"] + ".")
        if len(lines) == 1:
            lines.append("Developer information is unavailable.")
    limit = min(config.maximum_spoken_words, 55 if mode == "quick" else 250)
    return " ".join(clean(" ".join(lines)).split()[:limit]).rstrip(".,") + "."


def card(view):
    def count(key):
        return view[key] if view[key] is not None else "n/a"

    summary = (f"{view['weather_summary']}\nPending {count('pending')}   Overdue {count('overdue')}"
               f"   Reminders {count('reminders')}\nTop task: {view['highest_priority'] or '-'}")
    lines = [view["local_date"], summary]
    for name, source in view["sources"].items():
        value = source.get("data")
        lines.append("\n" + name.upper())
        if value is None:
            lines.append("Unavailable")
        elif name == "tasks":
            for key in ("overdue", "today", "important", "upcoming"):
                lines.append(key.title())
                lines.extend(f"{r['priority']} | {r['title']} {r['due_at'] or ''}" for r in value[key])
        elif name == "news":
            lines.extend(f"{r['title']}\n{r['url']}" for r in value)
        elif name == "forecast":
            lines.extend(f"{r['date']} {r['condition']} {r['minimum_temperature']} to {r['maximum_temperature']} C"
                         for r in value["forecast"])
        elif name == "projects":
            lines.extend(r["name"] + (" running" if r["running"] else " stopped") for r in value)
        elif name == "reminders":
            lines.extend(f"{brief_time(r['scheduled_at'])} {r['title']} ({r['status']})" for r in value)
        else:
            lines.extend(f"{k.replace('_', ' ')}: {v if v is not None else 'unavailable'}"
                         for k, v in value.items() if k not in ("success", "active_priorities"))
    return summary, "\n".join(lines)
