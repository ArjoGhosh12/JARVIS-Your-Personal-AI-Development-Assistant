import re
from pathlib import PureWindowsPath


def analyze(text,names):
    rows = names("ListItem","DataItem")
    lines = text.splitlines()
    path = next((m[0] for s in names("Edit","ToolBar")+lines if (m:=re.search(r"[A-Z]:\\[^\n]*",s,re.I))),"")
    files = list(dict.fromkeys([s for s in rows if PureWindowsPath(s).suffix]+
                 re.findall(r"(?<!\S)[\w-]+\.[a-zA-Z0-9]{1,8}(?=\s|$)",text)))[:20]
    folders = [s for s in rows if any(line.startswith(s+" ") and "file folder" in line.lower()
                                     for line in lines)]
    details = [line[:160] for line in lines if re.search(r"\d+ (?:[KMG]B|bytes)|\d+[/.-]\d+[/.-]\d+",line,re.I)]
    return dict(directory=path,files=files,folders=folders,items=rows,details=details[:20],
                extensions=sorted({PureWindowsPath(s).suffix for s in files}))
