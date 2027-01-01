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
    m = re.fullmatch(r"(start|run|stop) (?:(?:its|the|my|that|this) )?(?:dev(?:elopment)? )?server(?: for (.+))?",cmd)
    if m:
        return ("stop" if m[1]=="stop" else "start",m[2] or "it","")
    if context and cmd in {"check the errors","check errors","show the errors","check its errors","check the logs"}:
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

