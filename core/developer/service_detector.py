
import json
import ast
from pathlib import Path

from core.developer.discovery import discover_projects


def detect_services(project_path):

    root = Path(project_path)
    services = []

    # Node.js applications
    package_file = root / "package.json"

    if package_file.is_file():

        package = json.loads(
            package_file.read_text(encoding="utf-8")
        )

        scripts = package.get("scripts", {})

        for script in ["dev", "start:dev", "start", "serve"]:

            if script in scripts:

                services.append({
                    "name": f"node-{script}",
                    "type": "node",
                    "cwd": str(root),
                    "command": ["npm", "run", script],
                    "requires_configuration": True
                })

    # Django
    if (root / "manage.py").is_file():

        services.append({
            "name": "django",
            "type": "python",
            "cwd": str(root),
            "command": [
                "python",
                "manage.py",
                "runserver"
            ],
            "requires_configuration": True
        })

    # FastAPI and Streamlit
    for file in root.glob("*.py"):

        try:
            source = file.read_text(
                encoding="utf-8",
                errors="ignore"
            )

            tree = ast.parse(source)

        except (OSError, SyntaxError):
            continue

        for node in ast.walk(tree):

            if isinstance(node, ast.Assign):

                value = node.value

                if (
                    isinstance(value, ast.Call)
                    and isinstance(value.func, ast.Name)
                    and value.func.id == "FastAPI"
                ):

                    for target in node.targets:

                        if isinstance(target, ast.Name):

                            services.append({
                                "name": f"fastapi-{file.stem}",
                                "type": "python",
                                "cwd": str(root),
                                "command": [
                                    "python",
                                    "-m",
                                    "uvicorn",
                                    f"{file.stem}:{target.id}"
                                ],
                                "requires_configuration": True
                            })

        if "import streamlit" in source:

            services.append({
                "name": f"streamlit-{file.stem}",
                "type": "python",
                "cwd": str(root),
                "command": [
                    "python",
                    "-m",
                    "streamlit",
                    "run",
                    file.name
                ],
                "requires_configuration": True
            })

    # Docker Compose
    compose_files = [
        "docker-compose.yml",
        "docker-compose.yaml",
        "compose.yml",
        "compose.yaml"
    ]

    if any((root / name).is_file()
           for name in compose_files):

        services.append({
            "name": "docker-compose",
            "type": "docker",
            "cwd": str(root),
            "command": [
                "docker",
                "compose",
                "up",
                "-d"
            ],
            "requires_configuration": True
        })

    return services


def discover_all_services():

    results = []

    for project in discover_projects():

        paths = {project["path"]}

        for component in project["components"]:
            paths.add(component["path"])

        services = []

        for path in sorted(paths):

            try:
                services.extend(detect_services(path))

            except (OSError, ValueError):
                continue

        results.append({
            "project": project["name"],
            "path": project["path"],
            "services": services
        })

    return results


if __name__ == "__main__":

    print(json.dumps(
        discover_all_services(),
        indent=4
    ))
