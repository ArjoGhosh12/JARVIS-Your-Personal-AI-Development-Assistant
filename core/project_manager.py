
import json
import os
import shutil
import subprocess

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent

CONFIG_PATH = BASE_DIR / "config" / "projects.json"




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

    from core.context.project_resolver import verified_project
    return verified_project(name)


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

    projects = load_projects(automatic=True)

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


def start_project(name, *, approved_preview=None):
    from core.developer.server_manager import server_manager
    key,item = find_project(name)
    configured = server_manager.load_config()
    overrides = next((v for k,v in configured.items() if k.casefold()==key.casefold()),None)
    if overrides is None:
        preview = server_manager.preview(key,Path(item["path"]))
        if not preview:
            return {"success":False,"message":"No supported development command was found."}
        if approved_preview!=preview:
            return {"success":False,"message":"The detected command requires one-time approval."}
        return server_manager.start(key,"local-dev",approved_preview=approved_preview)
    results = [server_manager.start(key,service) for service,data in overrides.items() if data.get("enabled")]
    return {"success":bool(results) and all(r["success"] for r in results),"services":results,
            "message":" ".join(r["message"] for r in results) or "No enabled services configured."}


def open_and_start_project(name):
    editor = open_project(name)
    result = start_project(name)
    return dict(result,editor=editor)
