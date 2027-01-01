from core import identity as brand
import re
import time
import webbrowser
from core.project_manager import load_projects, normalize

URL = "http://127.0.0.1:8765/engineering"


def match(text):
    cmd = re.sub(brand.PREFIX, "", " ".join(text.lower().split())).rstrip(".?!")
    if re.fullmatch(r"(?:analy[sz]e (?:my )?.+ project|create an implementation plan for .+|"
                    r"inspect the backend architecture|find the cause of this development error|"
                    r"review my uncommitted changes|show (?:the )?(?:proposed changes|test results)|"
                    r"(?:show|open|cancel|approve|run|apply|execute|rollback) .*engineering.*)", cmd):
        return cmd


def handle(cmd, agent):
    rows = agent.sessions()
    if cmd.startswith(("approve","run","apply","execute","rollback")):
        return "Review the proposal in Engineering and request voice or keyboard approval."
    if cmd.startswith("cancel"):
        if cmd != "cancel the current engineering task":
            return "Say cancel the current engineering task."
        key = agent.active or (rows[0]["id"] if rows and rows[0]["state"]=="Awaiting approval" else None)
        if key:
            agent.cancel(key)
            return "Engineering cancellation requested."
        return "No active engineering task."
    if cmd.startswith(("show","open")):
        webbrowser.open(URL)
        if rows:
            task = agent.store.get(rows[0]["id"])
            if "test" in cmd:
                return "Latest tests " + task["test"]["status"]
            if "changes" in cmd:
                return f'{len(task["patch"])} proposed files. Review the dashboard.'
            return "Opening engineering. Latest session " + task["state"]
        return "Opening engineering. No sessions yet."
    projects = load_projects()
    if cmd.startswith(("analy","create")):
        name = re.sub(r"^(?:analy[sz]e (?:my )?|create an implementation plan for )", "", cmd)
        choices = [key for key,p in projects.items() if normalize(name.removesuffix(" project"))
                   in {normalize(n) for n in [key, p.get("name", key), *p.get("aliases", [])]}]
    else:
        from core.workspace.workspace_scheduler import workspace
        active = workspace.active_registered()
        choices = [rows[0]["project"]] if rows and time.time()-rows[0]["updated"] < 300 else (
            [active] if active in projects else list(projects))
    if not choices and cmd.startswith(("analy","create")):
        from core.project_manager import find_project
        try:
            key, project = find_project(name)
        except ValueError as error:
            return str(error)
        if key not in projects:
            return "Found "+project["path"]+". Engineering access requires an authorized workspace."
        choices = [key]
    if len(choices) != 1:
        return "Which registered project? Say analyze my project by name first."
    agent.create(choices[0], cmd, [])
    return "Starting local inspection. Specify the desired behaviour and files in Engineering for edits."
