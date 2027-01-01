
import subprocess
from pathlib import Path

from core.developer.discovery import discover_projects


def resolve_project(project_name):

    name = project_name.strip().casefold()

    from core.workspace.project_registry import lookup
    configured = lookup(name)
    if configured:
        return configured
    projects = discover_projects()

    exact = [
        project for project in projects
        if project["name"].casefold() == name
    ]

    if len(exact) == 1:
        return Path(exact[0]["path"])

    matches = [
        project for project in projects
        if name and name in project["name"].casefold()
    ]

    if len(matches) == 1:
        return Path(matches[0]["path"])

    if len(matches) > 1:
        raise ValueError(
            "Multiple projects matched: "
            + ", ".join(p["name"] for p in matches)
        )

    raise ValueError(f"Project not found: {project_name}")


def inspect_registered(path, *arguments):
    """Fixed read operations without checkout filters or worktree refresh."""
    import os
    import shutil
    if arguments[0] not in {"ls-files", "ls-tree", "log", "symbolic-ref", "cat-file"}:
        raise ValueError("Unsupported inspection")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0")
    git = shutil.which("git.exe" if os.name == "nt" else "git", path=env["PATH"])
    if not git or Path(git).resolve().is_relative_to(path):
        raise ValueError("Trusted Git executable required")
    return subprocess.run(
        [git, "--no-pager", "--literal-pathspecs", "-C", str(path),
         "-c", "core.fsmonitor=false", "-c", "core.hooksPath=NUL", *arguments],
        env=env, capture_output=True, timeout=4, check=True, shell=False).stdout


def tracked_changes(path):
    """Inspect only an explicitly registered worktree without refreshing its index."""
    import os
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    result = subprocess.run(
        ["git", "--no-optional-locks", "-C", str(path), "-c", "core.fsmonitor=false",
         "status", "--porcelain=v1", "-uno", "--ignore-submodules=all"],
        env=env, capture_output=True, timeout=2, check=True, shell=False)
    return bool(result.stdout.strip())


def run_git(project_name, arguments):

    path = resolve_project(project_name)

    result = subprocess.run(
        ["git", "-C", str(path), *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=30,
        shell=False
    )

    return {
        "success": result.returncode == 0,
        "project": path.name,
        "output": result.stdout.strip()[:12000],
        "error": result.stderr.strip()[:4000]
    }


def git_status(project_name):

    return run_git(
        project_name,
        ["status", "--short", "--branch"]
    )


def git_branches(project_name):

    return run_git(
        project_name,
        ["branch", "-a"]
    )


def git_history(project_name, limit=10):

    limit = max(1, min(int(limit), 30))

    return run_git(
        project_name,
        [
            "log",
            f"-{limit}",
            "--pretty=format:%h | %ad | %s",
            "--date=short"
        ]
    )


def git_changes(project_name):

    return run_git(
        project_name,
        ["diff", "--stat"]
    )


def git_staged_changes(project_name):

    return run_git(
        project_name,
        ["diff", "--cached", "--stat"]
    )
