import re
from core.identity import strip_prefix

EDITOR = r"(?:v\s*s\s*code|visual studio code|vs coat|vs cod)"
APPS = rf"(?:{EDITOR}|(?:google )?chrome|(?:file |windows )?explorer|browser)"
ORDINAL = {"first":0,"second":1,"third":2,"fourth":3,"fifth":4,"one":0,"two":1,"three":2}


def clean(text):
    text = " ".join(strip_prefix(text).lower().strip(" .!?,").split())
    text = re.sub(r"^no,? (?:the )?other (project|one)$",r"the other \1",text)
    return re.sub(r"^(?:(?:please|now|actually|then|okay|ok|and)[, ]+|(?:can|could|would) you )+","",text).removesuffix(" please").removesuffix(" instead")


def application(value):
    if re.fullmatch(EDITOR,value):
        return "vscode"
    if "chrome" in value:
        return "chrome"
    return "browser" if value=="browser" else "explorer"


def ordinal(text):
    m = re.fullmatch(r"(?:the |option |number )?(\d{1,2}|first|second|third|fourth|fifth|one|two|three)(?: one| project| error)?",text)
    if m:
        return int(m[1])-1 if m[1].isdigit() else ORDINAL[m[1]]


def parse(cmd,context=False):
    """Return action, subject and application. Keep generic app/URL commands independent."""
    cmd = re.sub(r"\bit['\u2019]s\b","its",cmd)
    cmd = re.sub(r"[,.!?;:]+\s*"," ",cmd).strip() if "server" in cmd else cmd
    cmd = re.sub(r"^now\s+","",cmd)
    if cmd=="launch the website":
        return "start","it",""
    locally = re.fullmatch(r"(?:run|start|launch) (.+?) locally",cmd)
    if locally:
        return "start",locally[1] if locally[1]!="the website" else "it",""
    prefix = re.fullmatch(r"for (.+?),? (start|restart|run|launch|open|stop) (.+)",cmd)
    if prefix:
        cmd = prefix[2]+" "+prefix[3]
    subject = prefix[1] if prefix else "it"
    m = re.fullmatch(r"(?:run|start|launch|open) (?:the |its )?(frontend|backend|website locally)",cmd)
    if m:
        return "start",subject,m[1] if m[1]!="website locally" else ""
    m = re.fullmatch(r"(open|start|run|launch|stop|restart) (?:(its|the|my|that|this) )?"
                     r"(?:(?:local )?dev(?:elopment)? )?server(?:(?: for| of| in) (.+))?",cmd)
    if m:
        return (m[1] if m[1] in ("stop","restart") else "start",m[3] or subject,"")
    if prefix:
        return None
    m = re.fullmatch(r"open (?:the )?(.+?) folder",cmd)
    if m and not re.search(r"[:/\\]",m[1]):
        return "open",m[1],"explorer"
    if cmd in {"inspect this project","inspect the project structure","analyze this project's structure"}:
        return "structure","it",""
    m = re.fullmatch(r"(?:run|start|launch) (this project|that project|the project|it)",cmd)
    if m:
        return "start","it",""
    m = re.fullmatch(r"(?:open|start|run|launch) (.+?)(?:'s)? (?:dev(?:elopment)? )?server",cmd)
    if m:
        return "start",m[1],""
    m = re.fullmatch(r"(?:check|show|review) (?:my |the |its )?(?:git )?(changes|git status|staged changes)(?: (?:in|for|of) (.+))?",cmd)
    if m:
        return ({"changes":"git","git status":"status","staged changes":"staged"}[m[1]],m[2] or "it","")
    if context and cmd in {"check for errors","check the errors","check errors","show the errors","check its errors","check the logs"}:
        return "errors","it",""
    m = re.fullmatch(rf"use ({APPS})",cmd)
    if context and m:
        return "open","it",application(m[1])
    m = re.fullmatch(r"(?:open|launch|load)(?: up)? (.+)",cmd)
    if not m:
        return None
    target = m[1]
    app = re.search(rf" (?:in|with|using|on) ({APPS})$",target)
    if app:
        subject = target[:app.start()]
        if "://" in subject or (application(app[1]) in ("chrome","browser") and
                               "." in subject and "project" not in subject):
            return None
        return "open",subject,application(app[1])
    if re.fullmatch(APPS,target):
        return None
    if (re.search(r"\bproject\b",target) or target in {"it","that","that one","the other one","the same file"}
            or target.startswith("the one using ")):
        return "open",target,""
    return None

