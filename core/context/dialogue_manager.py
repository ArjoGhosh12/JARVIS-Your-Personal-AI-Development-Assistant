"""Resolve local project requests before independent tool routing."""
import re
from pathlib import Path
from .intent_resolver import clean, parse, ordinal, application, APPS
from .project_resolver import catalog, resolve, terms, valid
from .session_context import Pending, CANCEL, CFG, SIZE
from .action_continuation import execute, reply, launch_file

REFERENCES = {"the other project","the other one","the previous project","other one","that project"}
UNRELATED = re.compile(r"^(?:what|where|why|how|when|who|which|can|could|would|will|is|are|do|does|tell|show|find|list|open|launch|start|stop|read|search|look|explain|delete|run|check|close|send|remember|forget|create|set|remind|play|help|thanks?|yes|no|hi|hello|weather|time|cancel|approve|reject|don't|never)\b")


def default_app(ws):
    if CFG["knowledge_retrieval"]["search_persistent_memory"]:
        from core.memory.preference_manager import preference_manager
        if preference_manager.settings.get("enabled",True):
            value = str(preference_manager.get_preference("preferred_editor").get("value","")).lower()
            if re.fullmatch(APPS,value):
                return application(value)
    if ws.db is not None and CFG["knowledge_retrieval"]["search_developer_profile"]:
        with ws.lock:
            row = ws.db.execute("SELECT value FROM preferences WHERE kind='editor' AND state='explicit'").fetchone()
        if row and re.fullmatch(APPS,row[0].lower()):
            return application(row[0].lower())
    return ""


def request_slot(state,plan,text):
    reason = "multiple_candidates" if plan.choices or plan.services else ",".join(plan.unresolved)
    state.emit("CLARIFICATION_REQUIRED","slot_filling",reason)
    if CFG["pending_intents"]["enabled"]:
        plan.prompt = text
        state.pending = plan
        state.emit("PENDING_INTENT_CREATED","clarification")
    return reply(text)


def choose(state,plan,items,keys):
    plan.choices = tuple(keys[:CFG["entity_resolution"]["maximum_candidates"]])
    state.alternatives = plan.choices
    labels = [f"{i}. {items[k]['name']} in {Path(items[k]['path']).parent}" for i,k in enumerate(plan.choices,1)]
    return request_slot(state,plan,"Which project? "+"; ".join(labels))


def handle(text,state,ws,run,approve):
    cmd = clean(text)
    plan = state.pending
    recall = state.recall(cmd)
    if recall:
        return recall
    selection = re.fullmatch(r"(?:what (?:is|was) |show )?(?:the )?(first|second|third|fourth|fifth)(?: result| one)",cmd)
    if selection and not plan and state.focus=="reminders":
        n = ordinal(selection[1])
        rows = state.entities["reminders"]["items"]
        if n<len(rows):
            state.entities["reminders"]["selected"] = rows[n]["id"]
            return reply(str(rows[n]["title"])+" / "+str(rows[n]["scheduled_at"]))
        return reply("That reminder was not in the returned list.")
    if selection and not plan and state.search_results:
        from core.filesystem.filesystem_commands import select_result
        n = ordinal(selection[1])
        if n>=len(state.search_results) or not select_result(state,n):
            return reply("That result is unavailable.")
        return reply(state.search_results[n]["path"])
    if cmd in {"when was it last modified","tell me when it was last modified"} and state.focus=="file":
        from core.workspace.project_fingerprint import identity
        from datetime import datetime
        item = state.entities.get("file",{})
        path = Path(item.get("path",""))
        if path.is_file() and identity(path)==item.get("fid"):
            return reply("Last modified "+datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="minutes"))
        return reply("That file is no longer available at its verified location.")
    state.intent = ""
    if cmd in CANCEL:
        state.pending = None
        state.goal = ""
        return reply("Cancelled." if plan else "No pending clarification.")
    if cmd.startswith("call this project ") and state.projects:
        from core.project_manager import normalize
        alias = normalize(cmd.removeprefix("call this project "))
        key = state.projects[-1]
        if not 2<=len(alias)<=80:
            return reply("Please use a short project alias.")
        if ws.db is not None and CFG["privacy"]["persist_confirmed_aliases"]:
            with ws.lock,ws.db:
                ws.db.execute("INSERT OR REPLACE INTO options VALUES(?,?)",("alias."+alias,key))
        state.aliases[alias] = key
        if len(state.aliases)>SIZE:
            state.aliases.popitem(last=False)
        return reply("Project alias saved.")
    if re.fullmatch(r"explain (?:the )?\w+ error",cmd):
        n = ordinal(cmd.removeprefix("explain "))
        if n is not None and 0<=n<len(state.errors):
            kind,hint = state.errors[n]
            return reply(kind+". "+hint)
        return reply("I don't have that error in a verified log result.")
    cmd = cmd.replace("the project we were discussing","the same project").replace("the file you just found","the same file")
    if cmd=="open the website we opened" and state.service:
        cmd = "open it in chrome"
    if cmd in {"the previous error","explain the previous error"} and state.errors:
        return reply(". ".join(state.errors[-1]))
    parsed = parse(cmd,bool(state.projects or plan))
    if parsed and parsed[0] in ("start","stop","restart"):
        state.emit("SERVER_COMMAND_DETECTED","intent_parser",parsed[0])
    correction = re.match(r"^(?:actually|no[, ]+|use )",text.lower()) or "instead" in text.lower()
    if parsed and parsed[1]=="it" and plan and not plan.project and not cmd.startswith("use "):
        plan = Pending(parsed[0],parsed[2])
        return request_slot(state,plan,"Which project?")
    if not parsed and cmd in REFERENCES and (plan or state.last):
        parsed = ("open",cmd,"")
    if not parsed and correction and cmd.startswith("open ") and (plan or state.projects):
        parsed = ("open",cmd[5:],"")
    service = ""
    if parsed:
        action,subject,app = parsed
        file_reference = subject in {"the same file","that file","this file"} or (
                subject=="it" and state.focus=="file")
        if file_reference and action!="open":
            return request_slot(state,Pending(action,app),"Which project?")
        if file_reference:
            state.pending = None
            if app and app!="vscode":
                return reply("I can reopen the verified file in VS Code.")
            return launch_file(state,ws)
        if action=="open" and not app and (correction or subject in REFERENCES or subject in {"it","that","that one"}):
            app = plan.application if plan else (state.apps[-1] if state.apps else "")
        if plan and plan.action=="open" and cmd.startswith("use "):
            plan.application = app
            subject = ""
        else:
            plan = Pending(action,app)
        state.goal = text[:300]
    elif plan:
        subject = cmd
        app_match = re.fullmatch(rf"(?:in |use )?({APPS})",cmd)
        if app_match:
            plan.application = application(app_match[1])
            subject = ""
        elif UNRELATED.match(cmd) or len(cmd)>120 or len(cmd.split())>12 or "?" in text:
            state.pending = None
            return None
        elif plan.services:
            idx = ordinal(cmd)
            service = next((s for s in plan.services if s.casefold()==cmd),"")
            if idx is not None and 0<=idx<len(plan.services):
                service = plan.services[idx]
            if not service:
                state.pending = None
                return None
        else:
            named = re.fullmatch(rf"(.+) (?:in|with) ({APPS})",cmd)
            if named:
                subject,plan.application = named[1],application(named[2])
    else:
        return None
    state.pending = None
    if state.turn_meta and state.turn_meta[-1]["pending"]:
        state.emit("PENDING_INTENT_RESOLVED","clarification")
    state.intent = plan.action
    state.emit("INTENT_RESOLVED","local",plan.action)
    items = catalog()
    if not plan.project:
        keys = []
        index = ordinal(subject)
        if index is not None and plan.choices:
            if not 0<=index<len(plan.choices):
                return request_slot(state,plan,"Choose a listed project number.")
            keys = [plan.choices[index]]
        elif subject and terms(subject):
            keys = resolve(subject,state,ws,items)
        if len(keys)>1:
            return choose(state,plan,items,keys)
        if not keys:
            if not subject or not terms(subject) or subject in {"it","that","this project","that project"}:
                return request_slot(state,plan,"Which project?")
            if "yesterday" in subject:
                return request_slot(state,plan,"I have no verified project opening from yesterday. Which project?")
            if not parsed and not plan.choices:
                # Unmatched names stay local and cannot be interpreted as tool calls.
                return request_slot(state,plan,"No verified project matched that name. Which project?")
            source = "the registry and workspace"
            if ws.index is not None and not ws.paused:
                source += ", the filesystem index and nearby project folders"
            return request_slot(state,plan,f"I found no verified match in {source}. Which project?")
        plan.project = keys[0]
        if not plan.choices and subject not in REFERENCES:
            state.alternatives = ()
    if plan.project not in items or not state.activate(plan.project,items[plan.project]):
        return request_slot(state,Pending(plan.action,plan.application),"That project is unavailable. Which project?")
    if plan.action=="open" and not plan.application:
        plan.application = default_app(ws)
        if not plan.application:
            return request_slot(state,plan,"Which application? VS Code, File Explorer or Chrome?")
    return execute(state,ws,plan,items,service,run,approve)

