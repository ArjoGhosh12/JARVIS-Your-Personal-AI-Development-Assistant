import re
from .code_analyzer import LANG
from .error_analyzer import FILE


def analyze(title,text,names):
    first = re.split(r" [-—] ",title)[0].lstrip("●* ")
    active = first if FILE.fullmatch(first) else ""
    tree = names("TreeItem")
    refs = FILE.findall("\n".join([active,*names("TabItem"),*tree,text]))
    return dict(active_file=active,language=LANG.get(active.split(".")[-1].lower(),""),
                files=list(dict.fromkeys(n for n,_ in refs))[:20],explorer=tree,
                problems=bool(re.search(r"\bPROBLEMS\b",text,re.I)))
