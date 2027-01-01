"""Ephemeral, local-only state. Access serialized by the existing agent lock."""
import json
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
         "clear conversation context","clear context","forget this conversation","new topic","start over",
         "clear current context","reset conversation","clear conversational context"}
CANCEL = {"cancel that","never mind","nevermind","forget it","cancel","cancel conversation"}


@dataclass
class Pending:
    action: str
    application: str = ""
    project: str = ""
    choices: tuple = ()
    services: tuple = ()
    expires: float = field(default_factory=lambda: time.monotonic()+CFG["pending_intents"]["expiration_seconds"])

    @property
    def unresolved(self):
        return tuple(name for name,missing in (
            ("project",not self.project),("application",self.action=="open" and not self.application),
            ("service",bool(self.services))) if missing)


class Session:
    def __init__(self):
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
        self.chat = Conversation(dict(maximum_context_turns=min(20,self.turns.maxlen),
                                      context_characters=min(6000,CONV["maximum_context_tokens"]*3),
                                      follow_up_timeout_seconds=IDLE,continuous_mode=True))

    def reference(self,key):
        self.focus = "project"
        if self.projects and self.projects[-1]!=key:
            self.service = None
            self.errors = ()
        if key in self.projects:
            self.projects.remove(key)
        self.projects.append(key)

    def record(self,question,response):
        # Private exchanges retain structured references only.
        public = response.get("conversational") and not response.get("private")
        if len(self.turns)==self.turns.maxlen and CONV["summarize_older_turns"]:
            intent,prior,_ = self.turns[0]
            topic = " ".join(prior.split()[:8]) if prior else intent
            self.summary = (self.summary+" | "+topic)[-400:]
        self.turns.append((self.intent or "conversation",question[:500] if public else "",
                           response.get("reply","")[:900] if public else ""))
        self.chat.remember(question,response)
        self.touched = time.monotonic()

    def success(self,action,key,app="",service=""):
        self.reference(key)
        if app:
            self.apps.append(app)
        self.last = (action,key,app,service)
        self.results.append(self.last)
        if service:
            self.service = (key,service)


sessions = OrderedDict()


def get_session(sid,reset=False):
    now = time.monotonic()
    for key in list(sessions):
        if now-sessions[key].touched>=IDLE:
            del sessions[key]
    if reset or sid not in sessions:
        sessions[sid] = Session()
    sessions.move_to_end(sid)
    if len(sessions)>32:
        sessions.popitem(last=False)
    state = sessions[sid]
    state.touched = now
    if state.pending and now>=state.pending.expires:
        state.pending = None
    return state

