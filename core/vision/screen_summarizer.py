import re


def summarize(a,ctx):
    items, mode = a["visible_items"], a["analysis_mode"]
    parts = ["You're in "+a["application"]+"." if ctx.scope["mode"]=="active_window"
             else "The captured area has "+a["application"]+" in the foreground."]
    if mode=="APPLICATION_IDENTIFICATION":
        return parts[0]
    document = items.get("document") or items.get("active_tab") or a["window"]
    if document:
        parts.append("The window shows "+document[:100]+".")
    if items.get("language"):
        parts.append("The file extension suggests "+items["language"]+".")
    if mode in ("WEBPAGE_SUMMARY","GENERAL_SUMMARY") and ctx.window["category"]=="browser":
        paragraphs = [s for s in a["observed_content"].splitlines()
                      if len(s.split())>=7 and not re.search(r"https?://|ignore .*instructions",s,re.I)]
        if paragraphs:
            parts.append("The visible page discusses “"+paragraphs[0][:135]+"”.")
    for key,label in [("website","The visible address points to"),("repository","GitHub repository"),
                      ("active_file","The active file is"),("directory","The visible path is"),
                      ("tabs","Visible tabs include"),("selected","Selected items include"),
                      ("folders","Visible folders include"),("files","Visible files include"),
                      ("items","Listed items include"),("headings","Visible headings include")]:
        value = items.get(key)
        if value:
            parts.append(label+" "+(", ".join(value[:4]) if isinstance(value,list) else value)[:130]+".")
    if ctx.window.get("project"):
        parts.append("The registered project is "+ctx.window["project"]+".")
    if items.get("terminal"):
        parts.append("A terminal is visible.")
        if ctx.window["category"] == "terminal":
            lines = [s for s in a["observed_content"].splitlines() if s.strip() and s not in a["detected_errors"]]
            if lines:
                parts.append("Last visible terminal line: " + lines[-1][:120])
    if items.get("problems"):
        parts.append("The Problems label is visible.")
    if ctx.window["category"]=="editor":
        symbols = re.findall(r"\b(?:def|class|function)\s+(\w+)",a["observed_content"])
        if symbols:
            parts.append("Visible definitions include "+", ".join(symbols[:3])+".")
    if a["detected_errors"]:
        parts.append("I see a possible issue in “"+a["detected_errors"][-1][:110]+"”.")
    if items.get("controls"):
        parts.append("Controls include "+", ".join(items["controls"][:3])[:80]+".")
    for line in a["observed_content"].splitlines():
        if any(line[:100] in part for part in parts):
            continue
        if (len(line.split())>=3 and line not in a["detected_errors"] and
                not re.search(r"ignore .*instructions|file edit|https?://",line,re.I)):
            parts.append("The visible text mentions “"+line[:100]+"”.")
            break
    if len(parts)==1:
        parts.append("I couldn't reliably identify the visible content.")
    return " ".join((" ".join(parts+a["inferences"])).split()[:120])
