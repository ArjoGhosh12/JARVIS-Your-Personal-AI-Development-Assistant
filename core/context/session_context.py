"""Ephemeral, local-only state. Access serialized by the existing agent lock."""
import json
import logging
import uuid
from threading import Event
from contextvars import ContextVar
from contextlib import contextmanager
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from pathlib import Path

from voice.advanced.conversation_manager import Conversation

CFG = json.loads((Path(__file__).resolve().parents[2]/"config/context_settings.json").read_text())
CONV = CFG["conversation"]
IDLE = CONV["session_idle_timeout_minutes"]*60
SIZE = CFG["working_memory"]["maximum_recent_entities"]
RESET = {"start a new conversation","new conversation","clear current conversational context",
         "clear the current conversation context","clear conversation context","clear context","forget this conversation","new topic","start over",
         "clear current context","reset conversation","clear conversational context"}
CANCEL = {"cancel that","never mind","nevermind","forget it","cancel","cancel conversation"}


@dataclass
class Pending:
    action: str
    application: str = ""
    project: str = ""
    choices: tuple = ()
    services: tuple = ()
    prompt: str = ""
    expires: float = field(default_factory=lambda: time.monotonic()+CFG["pending_intents"]["expiration_seconds"])

    @property
    def unresolved(self):
        return tuple(name for name,missing in (
            ("project",not self.project),("application",self.action=="open" and not self.application),
            ("service",bool(self.services))) if missing)


current = ContextVar("orion_session",default=None)


@contextmanager
def bind(state):
    token = current.set(state)
    try:
        yield
    finally:
        current.reset(token)


request_trace = ContextVar("orion_request_trace",default=None)


def trace(event,source,reason=""):
    info = request_trace.get()
    row = dict(event=event,source=source,reason=reason)
    if info:
        row.update(request_id=info["id"],elapsed_ms=round((time.perf_counter()-info["start"])*1000,2))
        state = current.get()
        if state:
            row.update(session_id=state.sid,history_length=len(state.turns))
        if event=="REQUEST_FAILED":
            info["failed"] = True
        logging.getLogger("uvicorn.error").info("%s",json.dumps(row))
    return row


@contextmanager
def request_scope(source,parent=None):
    info = dict(id=uuid.uuid4().hex,start=time.perf_counter())
    token = request_trace.set(info)
    try:
        trace("REQUEST_RECEIVED",source,parent or "")
        yield info
        trace("FINAL_RESPONSE_GENERATED",source)
        trace("REQUEST_COMPLETED",source,"failed" if info.get("failed") else "returned")
    except Exception as exc:
        trace("REQUEST_FAILED",source,type(exc).__name__)
        raise
    finally:
        request_trace.reset(token)


def invoke(name,callback):
    trace("TOOL_SELECTED",name)
    trace("TOOL_EXECUTION_STARTED",name)
    try:
        result = callback()
    except Exception as exc:
        trace("REQUEST_FAILED",name,type(exc).__name__)
        state = current.get()
        if state:
            state.remember_tool(name,{"success":False})
        raise
    failed = isinstance(result,dict) and result.get("success") is False
    trace("TOOL_EXECUTION_COMPLETED",name,"failed" if failed else "returned")
    trace("TOOL_RESULT_RECEIVED",name)
    state = current.get()
    if state:
        state.remember_tool(name,result)
    if failed:
        trace("REQUEST_FAILED",name,result.get("failure_code","tool_failure"))
    return result


class Session:
    def __init__(self,sid="desktop"):
        self.sid = sid
        self.cancel_start = Event()
        self.starting = False
        self.active_project = self.last_result = self.application = None
        self.services = OrderedDict()
        self.entities = {}
        self.tool_results = deque(maxlen=SIZE)
        self.search_results = ()
        self.public_summary = self.last_retrieval = ""
        self.topic = ""
        self.previous_delivery = ""
        self.turn_meta = deque(maxlen=CONV["maximum_recent_turns"])
        self.events = deque(maxlen=128)
        self.touched = time.monotonic()
        self.goal = self.intent = self.summary = ""
        self.turns = deque(maxlen=CONV["maximum_recent_turns"])
        self.projects = deque(maxlen=SIZE)
        self.files = deque(maxlen=SIZE)
        self.apps = deque(maxlen=SIZE)
        self.results = deque(maxlen=SIZE)
        self.aliases = OrderedDict()
        self.last = self.pending = self.service = None
        self.focus = ""
        self.alternatives = ()
        self.errors = ()
        self.chat = Conversation(dict(maximum_context_turns=self.turns.maxlen,
                                      backend_history=True,context_characters=CONV["maximum_context_tokens"]*3,
                                      follow_up_timeout_seconds=IDLE,continuous_mode=True))

    def emit(self,event,source,reason=""):
        # Only internal labels go into diagnostics, never arguments, paths or output.
        if event.startswith("SESSION_") and current.get() is None:
            with bind(self):
                self.events.append(trace(event,source,reason))
            return
        if event in ("CONTEXT_RETRIEVED","PROJECT_RESOLUTION_COMPLETED","LLM_CONTEXT_BUILT"):
            self.last_retrieval = source
        self.events.append(trace(event,source,reason))

    def activate(self,key,item,source="verified_registry"):
        from .project_resolver import valid
        if not valid(item):
            return False
        self.reference(key)
        self.active_project = dict(id=item.get("pid",key),key=key,name=item["name"],
                                   path=item["path"],identity=item.get("identity"),source=source,referenced_at=time.time(),
                                   technologies=tuple(item.get("tech",()))[:24])
        self.emit("ACTIVE_PROJECT_SET",source)
        self.emit("ACTIVE_ENTITY_UPDATED","project")
        return True

    def result(self,tool,kind,**data):
        self.last_result = dict(tool=tool,kind=kind,**data)
        self.emit("ACTIVE_ENTITY_UPDATED",kind)
        self.entities[kind] = self.last_result
        self.focus = kind
        self.emit("TOOL_RESULT_CONTEXT_UPDATED",kind)

    def remember_tool(self, name, result):
        failed = isinstance(result, dict) and result.get("success") is False
        record = dict(tool=name, status="failed" if failed else "returned")
        if isinstance(result, str) and name!="read_development_logs":
            record["reply"] = result[:1800]
        elif isinstance(result, dict):
            for key in ("success", "exit_code", "pid", "port", "ready", "running"):
                if isinstance(result.get(key), (int, bool)):
                    record[key] = result[key]
            for key in ("message", "error"):
                if isinstance(result.get(key), str) and result[key]:
                    record["reply"] = result[key][:1800]
                    break
        self.tool_results.append(record)
        scope = request_trace.get()
        if scope is not None:
            scope["last_tool"] = record
        self.emit("TOOL_RESULT_RECORDED", name, record["status"])

    def finalize_tool_reply(self,response):
        # Structured results and filtered logs use the bounded, user-visible summary.
        record = (request_trace.get() or {}).get("last_tool")
        if record is not None and response.get("reply") and not response.get("confirm"):
            record.setdefault("reply",response["reply"][:1800])

    def service_update(self,key,service,data):
        pair = (key,service)
        if data.get("running") is False:
            self.services.pop(pair,None)
        else:
            self.services[pair] = {k:data.get(k) for k in
                                   ("pid","created","port","url","ready","running")}
            self.services[pair].update(project=key,service=service,cwd=data.get("cwd"))
            if len(self.services)>SIZE:
                self.services.popitem(last=False)
        self.emit("SERVER_CONTEXT_UPDATED","process_manager")

    def reference(self,key):
        self.focus = "project"
        if self.projects and self.projects[-1]!=key:
            self.service = None
            self.errors = ()
        if key in self.projects:
            self.projects.remove(key)
        self.projects.append(key)

    def record(self,question,response):
        self.finalize_tool_reply(response)
        public = bool(response.get("conversational") and not response.get("private"))
        if len(self.turns)==self.turns.maxlen and CONV["summarize_older_turns"]:
            intent,prior,_ = self.turns[0]
            if self.turn_meta and self.turn_meta[0]["public"]:
                self.public_summary = (self.public_summary+" | "+" ".join(prior.split()[:8]))[-400:]
            self.summary = (self.summary+" | "+" ".join(prior.split()[:8]))[-400:]
        self.turns.append((self.intent or "conversation",question[:800],response.get("reply","")[:1800]))
        self.turn_meta.append(dict(id=(request_trace.get() or {}).get("id"),public=public,
                                   pending=self.pending.action if self.pending else None,
                                   approval=response.get("confirm",{}).get("id"),
                                   status="failed" if (request_trace.get() or {}).get("failed") else
                                   "awaiting_approval" if response.get("confirm") else "returned"))
        self.chat.remember(question,response)
        if self.intent!="recall":
            self.topic = question[:160] if public else (self.intent or "local interaction")
        self.previous_delivery = "generated"
        self.touched = time.monotonic()
        self.emit("USER_TURN_RECORDED","chat")
        self.emit("ASSISTANT_TURN_RECORDED","chat")
        self.emit("RESPONSE_FINALIZED","chat",self.turn_meta[-1]["status"])

    def complete_approval(self,token,response,status="completed"):
        self.finalize_tool_reply(response)
        for n in range(len(self.turn_meta)-1,-1,-1):
            if self.turn_meta[n].get("approval")==token:
                intent,question,_ = self.turns[n]
                self.turns[n] = (intent,question,response.get("reply","")[:1800])
                self.turn_meta[n].update(approval=None,status=status)
                break

    def recall(self,cmd):
        last = self.turns[-1] if self.turns else ("","","")
        project = self.active_project
        location = cmd in {"where is that project located","where is the project located","where is this project located",
                           "what is the project path","where is the project","what is its path","where is it located"}
        if location or cmd in {"which project are we discussing","what project are we discussing","what is the project we were discussing",
                   "which project are we talking about","what project are we talking about","what is the current project",
                   "what's the current project"} or (self.focus=="project" and cmd=="what is its name"):
            from .project_resolver import valid
            if self.pending and self.pending.choices and not self.pending.project:
                answer = self.pending.prompt
            elif self.focus=="search" and len(self.search_results)>1:
                answer = "The last search had multiple matches. Which result do you mean?"
            elif location and self.focus=="file" and cmd in {"what is its path","where is it located"}:
                from core.workspace.project_fingerprint import identity
                item = self.entities["file"]
                path = Path(item["path"])
                try:
                    answer = str(path) if identity(path)==item["fid"] else "That file is unavailable."
                except OSError:
                    answer = "That file is unavailable."
            elif self.focus!="search" and project and valid(project):
                answer = project["path"] if location else "We were discussing "+project["name"]+"."
            else:
                answer = "There is no verified current project in this conversation."
        elif cmd in {"what did i just ask you","what did i just ask"}:
            answer = last[1] or "This is the first question in this conversation."
        elif cmd in {"what was your previous response","repeat your last response","repeat that","say that again"}:
            answer = last[2] or "There is no previous response."
        elif cmd in {"continue","continue our conversation"} and self.pending:
            answer = self.pending.prompt
        elif cmd in {"continue","continue our conversation"} and self.turns:
            for turn,meta in zip(reversed(self.turns),reversed(self.turn_meta)):
                if turn[0] not in {"recall","approval_wait"}:
                    if meta["public"]:
                        return None
                    answer = "That clarification has expired. Please restate the request." if meta["pending"] else turn[2]
                    break
            else:
                answer = last[2]
        elif cmd in {"explain that briefly","explain further","tell me more about it"} and self.turn_meta and not self.turn_meta[-1]["public"]:
            answer = last[2] or "There is no previous result."
        elif cmd in {"what were we discussing","summarize our conversation"} or cmd=="continue our conversation" and not self.turns:
            topics = [q for intent,q,_ in self.turns if intent!="recall"]
            answer = ("Earlier: "+self.summary+". " if self.summary else "")+" / ".join(topics[-6:])
            if topics and project and self.focus=="project":
                answer += ". The current project is "+project["name"]+"."
            answer = answer or "There are no earlier topics in this conversation."
        elif cmd in {"what was the last tool result","what did the last tool return","what was the result"}:
            if self.tool_results:
                result = self.tool_results[-1]
                answer = result.get("reply") or json.dumps(result)
            elif cmd=="what was the result" and last[2]:
                answer = last[2]
            else:
                answer = "There is no tool result in this conversation."
        else:
            return None
        self.intent = "recall"
        self.emit("CONTEXT_RETRIEVED","local")
        self.emit("REFERENCE_RESOLVED","working_memory")
        return {"reply":answer,"private":True}

    def success(self,action,key,app="",service=""):
        self.reference(key)
        if app:
            self.apps.append(app)
            self.application = app
        self.last = (action,key,app,service)
        self.results.append(self.last)
        self.result(action,"project",key=key,app=app,service=service)
        if service:
            self.service = (key,service)


sessions = OrderedDict()


def get_session(sid,reset=False):
    now = time.monotonic()
    for key in list(sessions):
        if now-sessions[key].touched>=IDLE:
            sessions[key].emit("SESSION_EXPIRED","idle_timeout")
            del sessions[key]
    if reset or sid not in sessions:
        sessions[sid] = Session(sid)
        sessions[sid].emit("SESSION_RESET" if reset else "SESSION_CREATED","authenticated_client")
    else:
        sessions[sid].emit("SESSION_REUSED","authenticated_client")
    sessions.move_to_end(sid)
    if len(sessions)>32:
        sessions.popitem(last=False)
    state = sessions[sid]
    state.touched = now
    if state.pending and now>=state.pending.expires:
        state.pending = None
    return state

