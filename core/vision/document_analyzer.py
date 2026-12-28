import re


def summarize(text):
    lines = [s.strip() for s in text.splitlines() if s.strip()]
    rows = [s for s in lines if re.search(r"\S\s{3,}\S|\|.*\|",s)]
    return ("Visible heading or opening: "+lines[0][:150]+
            ". Selected visible excerpts: "+" / ".join((rows or lines[1:])[:4])[:500]
            if lines else "No legible document text.")
