import re
from .error_analyzer import FILE, evidence
from .privacy_controller import CFG

LANG = {"py":"Python","js":"JavaScript","jsx":"JavaScript","ts":"TypeScript","tsx":"TypeScript",
        "java":"Java","c":"C","cpp":"C++","cc":"C++","cu":"CUDA","ps1":"PowerShell","sql":"SQL"}


def source(context):
    """Compatibility helper. Only return a reference after explicit analysis."""
    if context.analysis.get("analysis_mode") not in ("CODE_INSPECTION","ERROR_DIAGNOSIS"):
        return ""
    return context.analysis.get("source","")


def describe(text):
    refs = FILE.findall(text)
    lang = LANG.get(refs[-1][0].split(".")[-1].lower()) if refs else None
    patterns = [(r"\bdef\s","Python"),("__global__","CUDA"),("std::","C++"),
                ("#include","C or C++"),("public class","Java"),("interface |: string","TypeScript"),
                ("function |=>","JavaScript"),(r"\bSELECT\b","SQL"),(r"\$\w+","PowerShell")]
    lang = lang or next((v for k,v in patterns if re.search(k,text,re.I)),"Unidentified language")
    functions = re.findall(r"(?:def |function |void |int |public \w+ )(\w+)\s*\(([^)]{0,90})\)",text)
    facts = [f"{n} takes {args or 'no visible parameters'}" for n,args in functions[:3]]
    for pattern,label in [(r"\b(for|while)\b","a loop"),(r"\bif\b","conditional logic"),
                          (r"\bSELECT\b","a database query"),(r"\bawait\b","an asynchronous wait")]:
        if re.search(pattern,text,re.I):
            facts.append(label)
    returns = re.findall(r"\breturn\s+([^\n]{1,100})",text)
    if returns:
        facts.append("returns "+returns[0])
    return lang+". "+(". ".join(facts) or "No clear function structure visible.")


def plan(context,agent):
    project = context.window.get("project")
    kind = evidence(context.ocr["text"])[1]
    if not project or not kind or not CFG["developer_analysis"]["integrate_engineering_agent"]:
        return "I need a confirmed registered project and a visible error. Select the project in Engineering."
    scope = []
    if context.analysis:
        from .code_inspector import resolve
        try:
            resolved = resolve(context)
            if resolved:
                scope.append(resolved[0])
        except Exception:
            pass
    agent.create(project,"Investigate a possible "+kind+" issue and propose a tested fix.",scope)
    return "Planning started in Engineering. Review any proposed changes there."
