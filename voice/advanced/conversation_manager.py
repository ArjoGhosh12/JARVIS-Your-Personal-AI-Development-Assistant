import time
import re
from functools import lru_cache
from zoneinfo import available_timezones
from collections import deque


CLARIFY = "Please specify the operation and target."


@lru_cache(maxsize=1)
def timezone_cities():
    # Recognize bare follow-ups locally without sending arbitrary fragments
    # to the geocoder when no city was requested.
    return {zone.split("/")[-1].replace("_", " ").casefold()
            for zone in available_timezones() if "/" in zone}


class Conversation:
    def __init__(self, options):
        self.options = options
        self.turns = deque(maxlen=options["maximum_context_turns"])
        self.dialogue = deque(maxlen=options["maximum_context_turns"])
        self.end()

    def end(self):
        self.dialogue.clear()
        self.phase = "standby"
        self.turns.clear()
        self.deadline = 0
        self.topic = None
        self.awaiting_city = False
        self.expanded_topic = None

    def wake(self):
        self.end()
        self.phase = "initial"

    def interrupt(self):
        # Keep only ordinary discussion through barge-in, never action state.
        recent = tuple(self.dialogue)
        self.end()
        self.dialogue.extend(recent)
        if recent:
            self.turns.append(recent[-1]["answer"][:1200])
        self.phase = "interrupted"

    def resume(self):
        self.phase = "resuming"
        self.deadline = time.monotonic()+self.options["follow_up_timeout_seconds"]

    def context(self, cmd):
        if self.phase in ("followup", "resuming") and time.monotonic() > self.deadline:
            self.end()
        if not self.dialogue:
            return []
        # Give independent live lookups and explicit operations their usual tools.
        live_lookup = re.search(
            r"\b(?:current time|time in|weather|forecast|temperature|latest news|"
            r"battery level|cpu usage|ram usage|git status|project status|server status)\b", cmd)
        if live_lookup or re.match(r"^(?:please )?(?:(?:can|could|would|will) you )?"
                    r"(?:open|close|start|launch|stop|run|restart|set|schedule|remind|"
                    r"add|save|delete|remove|send|type|install|search|look up|play|"
                    r"pause|turn|enable|disable|remember|forget|approve|confirm|reject|"
                    r"show (?:me )?(?:my |the )?(?:projects|notes|services|tasks|reminders)|"
                    r"check|list (?:my |the )?(?:projects|notes|services|tasks|reminders)|"
                    r"read|find|execute|cancel|shutdown|exit|go to)\b", cmd):
            if not self.options.get("backend_history"):
                self.dialogue.clear()
            return []
        # Keep whole pairs and always prefer the most recent exchanges.
        pairs, budget = [], self.options.get("context_characters",6000)
        for turn in reversed(self.dialogue):
            budget -= len(turn["question"]) + len(turn["answer"])
            if budget < 0:
                break
            pairs.append(dict(turn))
        return pairs[::-1]

    def remember(self, question, response):
        if (response.get("conversational") is not True or response.get("private")
                or "confirm" in response or not response.get("reply")):
            if not self.options.get("backend_history"):
                self.dialogue.clear()
            return
        self.dialogue.append(dict(question=question[:800], answer=response["reply"][:1800],
                                  interrupted=False))

    def expand(self, command, clean):
        """Use the previous subject only for a short location answer."""
        if self.phase != "followup" or time.monotonic() > self.deadline or not self.topic:
            return command
        prefix = re.match(r"^(?:and(?: in)?|in|what about|how about|for) ", clean)
        city = clean[prefix.end():] if prefix else clean
        city = city.removesuffix(" please").rstrip(",")
        if not re.fullmatch(r"[^\W\d_]+(?:[ ,.'-]+[^\W\d_]+){0,4}", city):
            return command
        if re.match(r"^(?:my|i|what|how|when|where|why|who|can|could|please|tell|show|check|"
                    r"open|close|run|start|stop|play|set|add|delete|remove|remind|remember|"
                    r"repeat|do|cancel|search|enable|disable|weather|time|the|your|no|yes|thanks|try|again|speak|list|send|read|create|forget|find|shutdown|exit|go|turn|launch)\b", city):
            return command
        if not (self.awaiting_city or prefix or city in timezone_cities()):
            return command
        self.expanded_topic = self.topic
        return f"{self.topic} in {city}"

    def complete(self, reply, command=""):
        self.topic = None
        self.awaiting_city = False
        # Only retain a read-only subject, never a previous executable request.
        subject = re.search(r"\b(weather|temperature|time)\b", self.expanded_topic or command.lower())
        self.expanded_topic = None
        if subject:
            prompt = reply.lower()
            asking = bool(re.search(r"\b(city|location|country|time zone|timezone)\b", prompt)
                          and ("?" in prompt or "specify" in prompt or "which" in prompt))
            if asking or re.match(r"^(?:it is currently|the local time is)\b", prompt):
                self.topic = "time" if subject[1] == "time" else "weather"
                self.awaiting_city = asking
        if self.phase == "clarify" and reply == CLARIFY:
            self.turns.clear()
            return
        self.turns.append(reply[:1200])
        self.phase = "followup"
        self.deadline = time.monotonic()+self.options["follow_up_timeout_seconds"]
        if not self.options["continuous_mode"]:
            self.end()

    def resolve(self, cmd):
        if self.phase in ("followup", "resuming") and time.monotonic() > self.deadline:
            self.end()
        # The authenticated backend resolves non-destructive references using verified entities.
        if self.options.get("managed_session") and cmd in {"open it","open that","open that one","launch it",
                                                          "repeat that","say that again","what was the result"}:
            return None
        if cmd in ("forget this conversation", "clear conversation context", "start over", "new topic"):
            self.end()
            self.phase = "initial"
            return "Starting fresh."
        if self.phase == "clarify":
            self.phase = "initial"
        if cmd in ("repeat that", "say that again", "what was the result"):
            if self.turns:
                return self.turns[-1]
        elif re.fullmatch(r"(?:open|delete|run|launch|remove|send|execute|restart|close) (?:it|that|them|that one)", cmd):
            pass
        elif cmd not in ("do that", "do it", "do it again", "try again", "repeat", "again"):
            return None
        self.dialogue.clear()
        self.phase = "clarify"
        return CLARIFY
