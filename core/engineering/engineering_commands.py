from core import identity as brand
import re
import time
import webbrowser
from core.project_manager import load_projects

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
    from core.context.session_context import current
    state = current.get()
    from core.context.project_resolver import verified_project
    from core.workspace.workspace_scheduler import workspace
    if cmd.startswith(("analy","create")):
        reference = re.sub(r"^(?:analy[sz]e |create an implementation plan for )", "", cmd)
    elif state and state.active_project:
        reference = "it"
    elif rows and time.time()-rows[0]["updated"] < 300:
        reference = rows[0]["project"]
    else:
        reference = workspace.active_registered() or (next(iter(projects)) if len(projects)==1 else None)
    if not reference:
        return "Which registered project should I inspect?"
    try:
        key,item = verified_project(reference,state=state,ws=workspace)
    except ValueError as error:
        return str(error)
    if key not in projects:
        return "Engineering access requires an authorized workspace."
    agent.create(key,cmd,[])
    if state and state.activate(key,item):
        state.success("engineering",key)
    return "Starting local inspection. Specify the desired behaviour and files in Engineering for edits."
