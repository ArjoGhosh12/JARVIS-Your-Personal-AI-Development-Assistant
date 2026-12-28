from .intent_classifier import MODES, normalize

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
    if cmd in ("prepare a fix","fix that error","fix the error on my screen","fix this terminal error"):
        return "plan"
    if cmd in ("inspect that code","what is causing that error","what's causing that error","what about that","explain that function",
               "what does that error mean","which line is causing the problem","how can i fix it","what should i do next"):
        return "revisit"
    if cmd in MODES and cmd != "read":
        if MODES[cmd]=="APPLICATION_IDENTIFICATION":
            return "app"
        if cmd not in GROUPS["follow"]:
            return "capture"
    return next((action for action, phrases in GROUPS.items() if cmd in phrases),None)
