import re
from . import browser_analyzer, editor_analyzer, file_explorer_analyzer
from .error_analyzer import evidence

APPS = {"powershell.exe":"PowerShell","pwsh.exe":"PowerShell","cmd.exe":"Command Prompt","chrome.exe":"Google Chrome","msedge.exe":"Microsoft Edge","brave.exe":"Brave",
        "zen.exe":"Zen Browser","firefox.exe":"Firefox","explorer.exe":"File Explorer",
        "code.exe":"Visual Studio Code","devenv.exe":"Visual Studio","idea64.exe":"IntelliJ IDEA",
        "pycharm64.exe":"PyCharm","windowsterminal.exe":"Windows Terminal","winword.exe":"Word"}


def analyze(ctx):
    w = ctx.window
    active = ctx.scope["mode"] == "active_window"
    controls = [c for c in ctx.controls if active and c.get("name") and not c.get("offscreen")
                and not c.get("password") and "[redacted]" not in c["name"]]

    def names(*kinds):
        return list(dict.fromkeys(c["name"] for c in controls if c["type"] in kinds))[:20]

    text = ctx.ocr["text"]
    lines = [line.strip() for line in text.splitlines() if line.strip() and "[redacted]" not in line]
    visible = "\n".join(lines+names("Text","Heading","ListItem"))
    items = dict(tabs=names("TabItem"), controls=names("Button","CheckBox","ComboBox","RadioButton"),
                 selected=[c["name"] for c in controls if c.get("selected")][:20])
    category = w["category"] if active else "other"
    title = w.get("title","") if active else ""
    if category=="browser":
        items.update(browser_analyzer.analyze(title,visible,names))
    elif category=="editor":
        items.update(editor_analyzer.analyze(title,visible,names))
    elif category=="explorer":
        items.update(file_explorer_analyzer.analyze(visible,names))
    elif category=="document":
        items["document"] = title or next(iter(names("Document")),"")
    if category=="terminal" or re.search(r"(?im)^\s*(?:terminal\b|PS [A-Z]:\\|[$>]\s)",visible):
        items["terminal"] = True
    errors = []
    for line in visible.splitlines():
        if re.search(r"\b(0|no) (errors?|warnings?|failures?|failed)\b",line,re.I):
            continue
        if evidence(line)[0] or re.search(r"\bwarning\b|ERR_[A-Z_]+",line,re.I):
            errors.append(line[:180])
    return dict(application=APPS.get(w["exe"].lower(),w["exe"]), window=title,
                visible_items=items, detected_errors=list(dict.fromkeys(errors))[-5:],
                observed_content=visible[:12000])
