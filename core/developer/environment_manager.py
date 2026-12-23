
import sys
import shutil
import subprocess
from pathlib import Path

from core.developer.git_manager import resolve_project


def executable_version(command):

    executable = shutil.which(command[0])

    if executable is None:
        return None

    try:

        result = subprocess.run(
            [executable, *command[1:]],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False
        )

        return (
            result.stdout.strip()
            or result.stderr.strip()
        )[:1000]

    except (OSError, subprocess.TimeoutExpired):

        return None


def inspect_environment(project_name):

    root = resolve_project(project_name)

    environments = []

    for name in [
        ".venv",
        ".venv313",
        "venv",
        "env",
        ".env313"
    ]:

        folder = root / name

        python = folder / "Scripts" / "python.exe"

        if python.is_file():

            environments.append({
                "type": "virtualenv",
                "name": name,
                "path": str(folder),
                "python": str(python)
            })

    dependency_files = [
        "requirements.txt",
        "pyproject.toml",
        "environment.yml",
        "package.json",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "Pipfile",
        "poetry.lock",
        "uv.lock",
        "Dockerfile",
        "docker-compose.yml",
        "compose.yml"
    ]

    return {
        "project": root.name,
        "path": str(root),
        "virtual_environments": environments,
        "dependency_files": [
            name
            for name in dependency_files
            if (root / name).is_file()
        ],
        "node_modules_installed": (
            root / "node_modules"
        ).is_dir(),
        "jarvis_python": sys.executable,
        "python_version": sys.version.split()[0],
        "node_version": executable_version(
            ["node", "--version"]
        ),
        "git_version": executable_version(
            ["git", "--version"]
        ),
        "docker_version": executable_version(
            ["docker", "--version"]
        ),
        "cuda_version": executable_version(
            ["nvcc", "--version"]
        )
    }
