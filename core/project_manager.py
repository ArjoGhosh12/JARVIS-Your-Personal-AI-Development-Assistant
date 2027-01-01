
import json
import os
import shutil
import subprocess

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

CONFIG_PATH = BASE_DIR / "config" / "projects.json"

RUNNING_SERVICES = {}


def configured_projects():

    with CONFIG_PATH.open(
        "r", encoding="utf-8"
    ) as file:

        projects = json.load(file)
    for key, project in projects.items():
        project.setdefault("name", key)
        # The registered assistant project moves with its own configuration.
        if key == "ORION" and project.get("use_workspace_root") is True:
            project["path"] = str(BASE_DIR)
    return projects


def load_projects(automatic=False):
    from core.workspace.project_registry import overlay
    return overlay(configured_projects(), automatic)


def normalize(text):

    return "".join(
        char for char in text.lower()
        if char.isalnum()
    )


def find_project(name):

    projects = load_projects(automatic=True)

    target = normalize(name)

    matches = [(key, project) for key, project in projects.items()
               if target and target in {normalize(item) for item in
                   (key, project.get("name", key), *project.get("aliases", []))}]
    if not matches:
        from core.filesystem.filesystem_search import related
        matches = [(k,p) for k,p in projects.items() if related(name,p.get("name",k))
                   or related(name,Path(p.get("path","")).name)]
    if len(matches) == 1:
        key, project = matches[0]
        if project.get("automatic"):
            from core.workspace.project_registry import lookup
            if lookup(key, automatic=True) != Path(project["path"]):
                raise ValueError("Workspace location changed. Refresh discovery.")
        return matches[0]
    if matches:
        raise ValueError("Multiple projects matched. "+" | ".join(p.get("path") or p.get("name",k) for k,p in matches[:6]))

    from core.filesystem.filesystem_context import locate
    suggestions = locate(name)
    if suggestions:
        raise ValueError("Possible locations pending verification. "+" | ".join(suggestions))
    raise ValueError(
        f"Project '{name}' is not registered."
    )


def get_project_path(project):

    path = Path(
        project["path"]
    ).expanduser().resolve()

    if not path.is_dir():

        raise FileNotFoundError(
            f"Project folder not found: {path}"
        )

    return path


def find_vscode():

    candidates = [

        Path(os.environ.get("LOCALAPPDATA", ""))
        / "Programs"
        / "Microsoft VS Code"
        / "Code.exe",

        Path(os.environ.get("ProgramFiles", ""))
        / "Microsoft VS Code"
        / "Code.exe",

        Path(os.environ.get("ProgramFiles(x86)", ""))
        / "Microsoft VS Code"
        / "Code.exe"

    ]

    for candidate in candidates:

        if candidate.is_file():

            return str(candidate)

    executable = shutil.which("Code.exe")

    if executable:

        return executable

    raise FileNotFoundError(
        "VS Code executable could not be located."
    )


def list_projects():

    projects = load_projects()

    return ", ".join(
        project["name"]
        for project in projects.values()
    )


def open_project(name):

    key, project = find_project(name)

    path = get_project_path(project)

    vscode = find_vscode()

    subprocess.Popen(

        [
            vscode,
            "--new-window",
            str(path)
        ],

        cwd=str(path),

        shell=False

    )

    return (
        f"Opened {project['name']} "
        f"in Visual Studio Code."
    )


def open_project_folder(name):

    key, project = find_project(name)

    path = get_project_path(project)

    os.startfile(str(path))

    return (
        f"Opened {project['name']} "
        "in File Explorer."
    )


def start_project(name):

    key, project = find_project(name)

    root = get_project_path(project)

    services = project.get("services", [])

    if not services:

        return (
            f"No development services are configured "
            f"for {project['name']}."
        )

    results = []

    for service in services:

        service_name = service["name"]

        service_key = f"{key}:{service_name}"

        existing = RUNNING_SERVICES.get(
            service_key
        )

        if existing and existing.poll() is None:

            results.append(
                f"{service_name} already running"
            )

            continue

        directory = (
            root / service["directory"]
        ).resolve()

        if not directory.is_relative_to(root):

            results.append(
                f"{service_name}: invalid directory"
            )

            continue

        if not directory.is_dir():

            results.append(
                f"{service_name}: directory not found"
            )

            continue

        command = service["command"]

        try:

            process = subprocess.Popen(

                command,

                cwd=str(directory),

                shell=False,

                creationflags=(
                    subprocess.CREATE_NEW_CONSOLE
                )

            )

            RUNNING_SERVICES[service_key] = process

            results.append(
                f"{service_name} launched"
            )

        except Exception as error:

            results.append(
                f"{service_name} failed: {error}"
            )

    return "; ".join(results)


def open_and_start_project(name):

    opened = open_project(name)

    started = start_project(name)

    return f"{opened} {started}"
