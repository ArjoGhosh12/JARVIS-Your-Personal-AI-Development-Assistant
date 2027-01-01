import hashlib
import os
import re
import json
from pathlib import Path
from core.developer.discovery import PROJECT_MARKERS
from core.developer.framework_detector import PYTHON_MAPPING, JS_MAPPING
from .drive_monitor import plain, allowed

LANG = dict(zip("py js jsx ts tsx c cpp cc hpp cu cuh java php rs go cs rb kt swift dart".split(),
                "Python JavaScript JavaScript TypeScript TypeScript C C++ C++ C++ CUDA CUDA Java PHP Rust Go C# Ruby Kotlin Swift Dart".split()))
HINTS = {"package.json":"JavaScript", "requirements.txt":"Python", "pyproject.toml":"Python",
         "cargo.toml":"Rust", "go.mod":"Go", "composer.json":"PHP", "pom.xml":"Java",
         "manage.py":"Python", "tsconfig.json":"TypeScript", "pipfile":"Python"}
TOOLS = {"package-lock.json":"npm","pnpm-lock.yaml":"pnpm","yarn.lock":"Yarn","poetry.lock":"Poetry",
         "dockerfile":"Docker","cmakelists.txt":"CMake","makefile":"Make","build.gradle":"Gradle",
         "build.gradle.kts":"Gradle","pom.xml":"Maven","cargo.toml":"Cargo","requirements.txt":"pip",
         "composer.json":"Composer","uv.lock":"uv","package.json":"Node.js",".git":"Git"}
MARKERS = {s.lower() for s in PROJECT_MARKERS} | HINTS.keys() | TOOLS.keys() | {"compose.yaml","docker-compose.yaml","setup.py","next.config.ts","next.config.mjs","next.config.js","vite.config.js","vite.config.ts"}
DEPS = {**PYTHON_MAPPING, **JS_MAPPING, "laravel/framework":"Laravel", "pytorch":"PyTorch",
        "opencv-python":"OpenCV", "opencv-python-headless":"OpenCV", "cuda":"CUDA"}
SERVICES = {"postgres":"PostgreSQL","postgresql":"PostgreSQL","psycopg2":"PostgreSQL","redis":"Redis",
            "mysql":"MySQL","mongodb":"MongoDB","mongoose":"MongoDB","sqlite":"SQLite","pymongo":"MongoDB"}


def entries(root):
    with os.scandir(root) as it:
        return {e.name.casefold():Path(e.path) for e in it}


def inspect(root, files, exclusions, cfg):
    markers = []
    for n,p in files.items():
        try:
            if (n in MARKERS or n.endswith((".sln",".csproj"))) and plain(p) and (p.is_file() or n==".git"):
                markers.append(n)
        except OSError:
            continue
    markers.sort()
    names = list(files)
    samples = sorted(n for n in names if n.endswith((".cu",".ipynb")))
    src = {}
    if samples and not markers:
        markers = samples[:3]
    if "src" in files and allowed(files["src"], exclusions) and files["src"].is_dir():
        try:
            src = entries(files["src"])
        except OSError:
            src = {}
        if not markers and not ("next-env.d.ts" in files and {"app","pages"} & src.keys()) and not (any(n.endswith(tuple("."+s for s in LANG)) for n in src)
                                and files.keys() & {"tests","test","include","lib","readme.md","docs"}):
            return
        names += list(src)
    elif not markers:
        if "next-env.d.ts" not in files or not {"app","pages"} & files.keys():
            return
    languages = {LANG[n.rsplit(".",1)[1]] for n in names if "." in n and n.rsplit(".",1)[1] in LANG}
    languages.update(HINTS[n] for n in markers if n in HINTS)
    if any(n.endswith(".ipynb") for n in names):
        languages.add("Jupyter")
    if "setup.py" in markers or "environment.yml" in markers:
        languages.add("Python")
    tools = {TOOLS[n] for n in markers if n in TOOLS}
    if any("compose." in n for n in markers):
        tools.update(["Docker","Docker Compose"])
    if any(n.endswith(".csproj") for n in markers):
        languages.add("C#")
    digest = hashlib.sha256()
    tokens = set()
    labels = []
    for n in markers:
        if not cfg["detect_dependencies"]:
            break
        if n in HINTS.keys() - {"manage.py"} or n == "environment.yml":
            p = files[n]
            try:
                if p.stat().st_nlink != 1 or not plain(p):
                    continue
                with p.open("rb") as stream:
                    data = stream.read(65536)
                digest.update(data)
                if n == "package.json":
                    package = json.loads(data)
                    for field in ("name","description"):
                        value = package.get(field)
                        if field=="name" and isinstance(value,str):
                            value = value.rsplit("/",1)[-1]
                        if isinstance(value,str) and 0<len(value)<=180 and not re.search(r"[:/@=]",value):
                            labels.append(value)
                    repository = package.get("repository")
                    if isinstance(repository,dict):
                        repository = repository.get("url")
                    if isinstance(repository,str):
                        slug = repository.rstrip("/").split("/")[-1].removesuffix(".git")
                        if re.fullmatch(r"[a-zA-Z0-9_-]{2,100}",slug):
                            labels.append(slug)
                    for section in ("dependencies","devDependencies","peerDependencies","optionalDependencies"):
                        deps = package.get(section)
                        if isinstance(deps,dict):
                            tokens.update(deps.keys())
                else:
                    tokens.update(re.findall(r"[@a-z0-9_/-]+", data.decode("utf8","ignore").lower()))
            except (OSError,ValueError,AttributeError,RecursionError):
                continue
    frameworks = {v for k,v in DEPS.items() if k in tokens}
    if any(n.startswith("next.config.") for n in markers) or "next" in tokens or (
            "next-env.d.ts" in files and {"pages","app"} & (files.keys() | src.keys())):
        frameworks.add("Next.js")
    if any(n.startswith("vite.config.") for n in markers):
        tools.add("Vite")
    if "manage.py" in markers:
        frameworks.add("Django")
    if cfg["detect_development_services"]:
        tools.update(v for k,v in SERVICES.items() if k in tokens)
    return dict(package_labels=labels,languages=sorted(languages), frameworks=sorted(frameworks), tools=sorted(tools),
                git_repository=".git" in markers, markers=markers, confidence=.7 if samples and markers == samples[:3] else .95 if markers else .65,
                fingerprint=digest.hexdigest() if tokens else None)

