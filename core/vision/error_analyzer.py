import re

RULES = (
    (r"commandnotfoundexception|not recognized as (?:the name|an internal)","PowerShell command lookup","The shell cannot find this command. Check spelling, installation and PATH."),
    (r"error TS\d+|is not assignable to type","TypeScript compilation","Check the reported type or symbol against its declaration."),
    (r"cannot find symbol","Java symbol lookup","The compiler cannot resolve the name. Check imports and classpath."),
    (r"undefined reference|unresolved external symbol","C/C++ linking","A definition is missing at link time. Check linked objects and libraries."),
    (r"cuda error|cuda out of memory|illegal memory access","CUDA","Check the device memory budget and kernel bounds."),
    (r"ERR_NAME_NOT_RESOLVED|ERR_CONNECTION_REFUSED","browser connection","Check the host name and whether the server is reachable."),
    (r"\b404\b.*not found|http.*404","HTTP routing","The server could not find that resource. Check the path and route."),
    (r"modulenotfounderror|importerror|cannot find module|no matching distribution","dependency","The runtime could not load a dependency. Check the package name and active environment."),
    (r"syntaxerror|unexpected token|expected .+ before","syntax","Inspect delimiters and indentation on the preceding line."),
    (r"nameerror|referenceerror|undeclared identifier","undefined identifier","The name could not be resolved here. Check spelling, scope and imports."),
    (r"typeerror|cannot convert","type mismatch","An operation or call rejected its inputs. Compare the argument types and count with the function signature."),
    (r"nullpointerexception|attributeerror","object access","Check the object and its initialization."),
    (r"git:|fatal: (?:not a git|could not|unable to|repository|refusing)|merge conflict","Git","Check the repository, branch and remote permissions."),
    (r"docker.*(?:failed|error|denied)|cannot connect to the docker daemon|daemon socket|error response from daemon","Docker","Check daemon availability and container logs."),
    (r"cuda error|out of memory","resource","Check available device memory and workload size."),
    (r"\b(?:401|403|unauthorized)\b","access","Check permissions and credential configuration privately."),
    (r"http.*[45]\d\d|api error|connection refused","service","Check the endpoint and server logs."),
    (r"error|exception|traceback|failed|undefined reference","runtime or build","Find the first failing operation and inspect its inputs.")
)
FILE = re.compile(r'([\w./\\-]+\.(?:py|js|tsx?|jsx|java|cpp|cc|c|cu|h|sql|ps1))\b(?:["\s,]*(?:line\s+|:|\()(\d+))?',re.I)


def evidence(text):
    hits = []
    for line in text.splitlines():
        if re.search(r"\b(?:no|0) (?:errors?|failed|failures?)\b",line,re.I):
            continue
        for pattern,kind,hint in RULES:
            if re.search(pattern,line,re.I):
                hits.append((line.strip()[:230],kind,hint))
                break
    return hits[-1] if hits else ("","","")


def explain(text):
    line,kind,hint = evidence(text)
    refs = FILE.findall(text)
    place = " ".join(filter(None,refs[-1])) if refs else "No reliable file or line visible."
    if not line:
        return "No clear error visible. "+place
    return (f"Observed text: {line}. Reference: {place}. Possible {kind} issue. {hint} "
            "You can ask me to create an implementation plan to fix it.")
