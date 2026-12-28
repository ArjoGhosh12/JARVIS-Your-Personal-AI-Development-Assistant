import re


def analyze(title,text,names):
    tab = re.split(r"\s+[-—]\s+(?:Google Chrome|Microsoft Edge|Mozilla Firefox|Brave|Zen Browser)\b",title)[0]
    candidates = names("Edit")
    if not candidates:
        candidates = [s for s in text.splitlines()[:3] if s.startswith(("https://","http://"))]
    url = next((m[1] for s in candidates if (m:=re.fullmatch(
        r"(?:Address(?: and search bar)?:\s*)?((?:https?://)?(?:[\w-]+\.)+[a-z]{2,}(?:/[\w./-]*)?)(?:[?#].*)?",s.strip(),re.I))),"")
    site = re.sub("^https?://","",url).split("/")[0]
    repo = re.match(r"(?:https?://)?github\.com/([\w.-]+/[\w.-]+)",url,re.I)
    kind = next((label for regex,label in [
        (r"ERR_[A-Z_]+|site can.t be reached","browser error page"),
        (r"search results|google search","search results"),
        (r"\bdocs\b|documentation","documentation")] if re.search(regex,title+"\n"+text,re.I)),"")
    return dict(active_tab=tab,visible_url=url,website=site,repository=repo[1] if repo else "",
                headings=names("Heading","HeaderItem","Document"),fields=names("Edit"),page_type=kind)
