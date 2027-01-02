import re
from .intent_classifier import MODES, normalize

# Only complete, affirmative requests authorize a new frame.
_SURFACE = r"(?:(?:my|the|this|your) )?(?:current |active )?(?:(?:computer|laptop|desktop|pc) )?(?:screen|display|active window)"
_DETAILS = r"(?:(?:all|the|full|complete|current|more|some|a|an|detailed|brief|quick) )*(?:details?|information|info|contents?|context|summary|overview|analysis|description|review)"
_REQUEST = re.compile(
    rf"(?:(?:see|look at|view|inspect|check|scan|analyze|describe|review|summarize|explain|read|access|capture|take a look at) {_SURFACE}(?: in detail| directly| and (?:tell me |describe )?what(?:'s| is) (?:on it|visible))?"
    rf"|(?:get|give|show|tell|provide|fetch|read|describe|list)(?: me)? (?:{_SURFACE} {_DETAILS}|{_DETAILS} (?:of|about|from|on|for) {_SURFACE})"
    rf"|(?:what(?:'s| is|s| are)|what (?:can|do) you see|what am i (?:doing|seeing|viewing|looking at))(?: (?:going|going on|happening|being displayed|displayed|open|shown|visible|running|there|present))? (?:on|in) {_SURFACE}"
    rf"|(?:tell me |describe |explain )?(?:everything |all )(?:you (?:can )?see )?on {_SURFACE}"
    rf"|(?:tell me about|give me a breakdown of|help me understand) {_SURFACE}"
    rf"|(?:what|which) (?:all |things |content |items )?(?:can you see|do you see|are visible|is visible) on {_SURFACE}"
    rf"|what (?:does {_SURFACE} (?:show|look like)|is {_SURFACE} (?:showing|displaying))"
    rf"|(?:what are )?{_SURFACE} {_DETAILS})"
)


def screen_request(cmd):
    if _REQUEST.fullmatch(cmd):
        return "capture"
    # Ask locally when intent is unclear. Never infer consent from a substring.
    if (re.search(r"\b(?:my (?:current |computer |laptop )?screen|screen (?:details|contents|context))\b", cmd)
            and re.search(r"\b(?:see|look|view|details|contents|showing|displayed|visible|happening|describe|analyze|check|inspect|summarize|review|read|what(?:'s| is) on)\b", cmd)):
        return "clarify"
    return None


GROUPS = {
    "app":["what application am i using","what app am i using"],
    "capture":["what is on my screen","what's on my screen","look at my screen",
               "review my screen","give me an overview of my screen","give me a screen overview",
               "give me an overall review of the screen","give me an overall review of my screen",
               "give me a overall review of the screen","summarize my screen","describe my screen",
               "analyze this screenshot","look at my active window","refresh your screen context",
               "read the text on my screen","explain the code on my screen",
               "explain this terminal error","explain the error on my screen",
               "why is my application failing","explain this graph","summarize this document",
               "explain this diagram"],
    "clear":["clear your screen context","clear screen context"],
    "cancel":["stop screen analysis","cancel screen analysis"],
    "dashboard":["open my vision dashboard","open vision dashboard"],
    "diagnostics":["show vision diagnostics"],
    "follow":["what does that error mean","which line is causing the problem",
              "how can i fix it","explain that function","what should i do next",
              "fix the error on my screen","fix this terminal error"],
    "plan":["now create an implementation plan to fix it","create an implementation plan to fix it",
            "create an engineering task to fix it"]
}


def match(text):
    cmd = normalize(text)
    if cmd in ("fix this error","fix this code","prepare a fix","fix that error","fix the error on my screen","fix this terminal error"):
        return "plan"
    if cmd in ("explain the error you found","inspect that code","what is causing that error","what's causing that error","what about that","explain that function",
               "what does that error mean","which line is causing the problem","how can i fix it","what should i do next"):
        return "revisit"
    if cmd in MODES and cmd != "read":
        if MODES[cmd]=="APPLICATION_IDENTIFICATION":
            return "app"
        if cmd not in GROUPS["follow"]:
            return "capture"
    return next((action for action, phrases in GROUPS.items() if cmd in phrases),None) or screen_request(cmd)
