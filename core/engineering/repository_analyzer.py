import os
import ast
import json
import re
from itertools import islice
from pathlib import Path
from .execution_policy import CFG, CONFIG, target, read, digest
from .git_agent import inspect


def semantic(root, objective):
    if not all(CFG["repository"][k] for k in ("use_semantic_search", "use_existing_project_index")):
        return []
    try:
        from .context_builder import semantic_paths
        return semantic_paths(root, objective)
    except Exception:
        return []


def analyze(root, objective, scope, check):
    files = []
    modified = {}
    remaining = CFG["repository"]["maximum_files_per_scan"]
    queue = [root]
    while queue and remaining > 0:
        check()
        with os.scandir(queue.pop(0)) as entries:
            for entry in islice(entries, remaining):
                remaining -= 1
                name = Path(entry.path).relative_to(root).as_posix()
                try:
                    directory = entry.is_dir(follow_symlinks=False)
                    path = target(root, name, directory)
                    if directory:
                        queue.append(path)
                    else:
                        files.append(name)
                        modified[name] = path.stat().st_mtime_ns
                except (ValueError, OSError):
                    continue
    hits = semantic(root, objective)
    words = set(re.findall(r"\w{3,}", objective.lower()))
    entries = [f for f in files if Path(f).stem in {"main","app","server","index","manage","__main__"}]
    configs = [f for f in files if Path(f).name in CONFIG]
    tests = [f for f in files if re.search(r"(^|/)(tests?/|test_)|_test\.py$|\.spec\.", f)]
    recent = sorted(modified, key=modified.get, reverse=True)[:6] if "uncommitted" in objective.lower() else []
    files.sort(key=lambda f: (f not in scope, f not in recent, f not in hits, f not in configs,
                              -sum(w in f.lower() for w in words), f not in entries, f not in tests, len(f)))
    hashes, symbols, deps, frameworks = {}, {}, set(), set()
    runners = set()
    for name in list(dict.fromkeys(scope + files))[:32]:
        check()
        try:
            data = read(root, name)
        except (ValueError, OSError):
            if name in scope:
                raise
            continue
        hashes[name] = digest(data)
        source = (data or b"").decode("utf-8-sig")
        code = source[:16000]
        symbols[name] = re.findall(r"(?m)^\s*(?:async )?(?:class|def|function) (\w+)", code)[:12]
        deps.update(re.findall(r"(?m)^(?:from|import) ([\w.]+)", code))
        if name in configs:
            deps.update(re.findall(r'(?m)^\s*"?([\w@/-]+)"?\s*(?:[=<>]|:)', code))
        if name.endswith(".py"):
            try:
                tree = ast.parse(source)
            except (SyntaxError, RecursionError):
                continue
            modules = {alias.name.split(".")[0] for node in ast.walk(tree)
                       if isinstance(node, ast.Import) for alias in node.names}
            modules.update(node.module.split(".")[0] for node in ast.walk(tree)
                           if isinstance(node, ast.ImportFrom) and node.module and not node.level)
            frameworks.update(modules & {"fastapi","django","flask","pytest","unittest"})
            if name in tests:
                runners.update(modules & {"pytest","unittest"})
                if any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                       and node.name.startswith("test_") for node in tree.body):
                    runners.add("pytest")
        elif Path(name).name == "package.json":
            try:
                package = json.loads(source)
                for section in ("dependencies","devDependencies"):
                    frameworks.update(set(package.get(section, {})) & {"react","vue","jest","vitest","express"})
            except (AttributeError, TypeError, ValueError, RecursionError):
                continue
        elif name in configs and (name.endswith("pytest.ini") or
                                  re.search(r"(?m)^\[(?:tool\.)?pytest[.\]]", code)):
            runners.add("pytest")
    return dict(sample=hashes, symbols=symbols, dependencies=sorted(deps)[:60],
                frameworks=sorted(frameworks), configuration=configs[:20], entries=entries[:20],
                tests=tests[:30], runners=sorted(runners), semantic_matches=[f for f in hits if f in hashes],
                git=inspect(root, list(hashes), check) if CFG["git"]["enabled"] and CFG["git"]["allow_read_operations"] else {})
