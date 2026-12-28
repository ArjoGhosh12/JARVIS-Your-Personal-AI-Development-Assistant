"""Local, read-only checks. No execution, imports of inspected modules or shell calls."""
import ast
import builtins
from pathlib import Path
import re
from .privacy_controller import CFG, clean
from .error_analyzer import FILE


def resolve(ctx):
    w = ctx.window
    if (not w.get("project") or w["category"] not in ("editor","terminal")
            or ctx.scope["mode"]!="active_window" or not CFG["code_inspection"]["use_authorized_source_files"]):
        return None
    from core.engineering.execution_policy import root_for, read
    from core.engineering.repository_analyzer import semantic
    root = root_for(w["project"])
    active = ctx.analysis["visible_items"].get("active_file")
    candidates = set()
    for raw in [active or "",*ctx.ocr["text"].splitlines()]:
        raw = raw.strip().replace("\\","/")
        match = re.fullmatch(r'(?:File ")?(.+?)(?:", line \d+.*|:\d+(?::\d+)?.*)?',raw)
        if not match:
            continue
        name = match[1]
        if not FILE.fullmatch(name) or "/" not in name or ".." in name:
            continue
        if active and Path(name).name!=Path(active).name:
            continue
        if Path(name).is_absolute():
            name = Path(name).relative_to(root).as_posix()
        candidates.add(name)
    if not candidates and active and Path(active).name == active and FILE.fullmatch(active):
        # Only accept a basename when the bounded project inventory is complete.
        from core.developer.codebase_indexer import codebase_indexer
        files = codebase_indexer.discover_source_files(root)
        if not files["truncated"] and not files["errors"]:
            for path in files["files"]:
                if path.name == active:
                    candidates.add(path.relative_to(root).as_posix())
    if len(candidates)!=1:
        return None
    name = candidates.pop()
    data = read(root,name)
    if not data:
        return None
    if CFG["developer_analysis"]["integrate_codebase_rag"] and CFG["code_inspection"]["use_repository_context"]:
        try:
            ctx.analysis["indexed_match"] = name in semantic(root,name)
        except Exception:
            ctx.analysis["limitations"].append("Project index unavailable.")
    return name,data.decode("utf-8-sig")


def python_checks(text,verified):
    try:
        tree = ast.parse(text)
    except SyntaxError as exc:
        if verified:
            yield f"Confirmed Python syntax error on line {exc.lineno}: {exc.msg}."
        else:
            yield "The visible fragment does not parse as Python. OCR or missing context may explain this."
        return
    nodes = list(ast.walk(tree))
    functions = {n.name:n for n in nodes if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
    bound = set(dir(builtins)) | set(functions) | {"__file__","__name__","__package__"}
    for n in nodes:
        if isinstance(n,ast.arg):
            bound.add(n.arg)
        elif isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store):
            bound.add(n.id)
        elif isinstance(n,ast.alias):
            bound.add(n.asname or n.name.split(".")[0])
        elif isinstance(n,(ast.ClassDef,ast.ExceptHandler)):
            bound.add(n.name)
    for n in nodes:
        where = f" at source line {n.lineno}" if verified and hasattr(n,"lineno") else ""
        issue = ""
        if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load) and n.id not in bound:
            issue = "undefined name or missing import for "+n.id
        elif isinstance(n,ast.ExceptHandler) and (not n.type or isinstance(n.body[0],ast.Pass)):
            issue = "exception swallowed or caught too broadly"
        elif isinstance(n,ast.If) and isinstance(n.test,ast.Constant):
            issue = "constant condition"
        elif isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in functions:
            args = functions[n.func.id].args
            params = args.posonlyargs+args.args
            if not n.keywords and not any(isinstance(x,ast.Starred) for x in n.args):
                if len(n.args)<len(params)-len(args.defaults) or (not args.vararg and len(n.args)>len(params)):
                    issue = "incorrect argument count for "+n.func.id
                for p,v in zip(params,n.args):
                    if (isinstance(p.annotation,ast.Name) and p.annotation.id in ("str","int","bool","list")
                            and isinstance(v,ast.Constant) and p.annotation.id!=type(v.value).__name__):
                        issue = "argument type mismatch for "+p.arg
        elif isinstance(n,ast.AsyncFunctionDef) and any(isinstance(c,ast.Call) and
                isinstance(c.func,ast.Attribute) and isinstance(c.func.value,ast.Name) and
                c.func.value.id in ("time","requests") for c in ast.walk(n)):
            issue = "blocking operation in asynchronous code"
        elif isinstance(n,(ast.For,ast.While)) and any(isinstance(child,(ast.For,ast.While)) for child in n.body):
            issue = "nested loop cost on large inputs"
        if issue:
            yield "Possible "+issue+where+"."


def inspect(ctx):
    if not CFG["code_inspection"]["enabled"]:
        return ["Local inspection is disabled."]
    try:
        resolved = resolve(ctx)
    except Exception:
        resolved = None
    name,text = resolved or (ctx.analysis["visible_items"].get("active_file",""),ctx.ocr["text"])
    ctx.analysis["source"] = "Registered source "+name if resolved else "Visible OCR only"
    if ctx.analysis.get("indexed_match"):
        ctx.analysis["source"] += " (also matched by the local project index)"
    findings = []
    if name.endswith(".py") or (not name and re.search(r"(?m)^\s*(def |import |from |print\()",text)):
        findings.extend(python_checks(text,bool(resolved)))
    for pattern,message in [
        (r"(?m)^\s*\w+\s*=\s*open\(","file handle may need a context manager"),
        (r"if\s*\(\s*\w+\s*=[^=>]","assignment inside a condition"),
        (r"catch\s*\([^)]*\)\s*\{\s*\}","empty exception handler"),
        (r"\b(?:malloc|cudaMalloc)\(","allocation needs a matching release"),
        (r"\b(?:sleep|wait|join)\s*\(","blocking call may stall the current thread")]:
        if re.search(pattern,text):
            findings.append("Possible issue: "+message+".")
    if not resolved:
        ctx.analysis["limitations"].append("No unambiguous authorized source path. OCR can omit code.")
    return list(dict.fromkeys(clean(f) for f in findings))[:12] or ["No definite defect established by the available checks."]
