
import os
import json
import time
import threading

from pathlib import Path

from core.developer.framework_detector import detect_frameworks


BASE_DIR = Path(__file__).resolve().parents[2]

SETTINGS_PATH = (
    BASE_DIR / "config" / "developer_settings.json"
)

PROJECT_MARKERS = {
    ".git",
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "environment.yml",
    "Dockerfile",
    "docker-compose.yml",
    "compose.yml",
    "pom.xml",
    "CMakeLists.txt",
    "Makefile",
    "Cargo.toml", "go.mod", "build.gradle", "composer.json", "compose.yaml",
    "manage.py"
}

EXCLUDED_DIRECTORIES = {
    ".git",
    ".venv",
    ".venv313",
    "venv",
    "env",
    "node_modules",
    "__pycache__",
    ".next",
    "dist",
    "build",
    "datasets",
    "dataset",
    "weights",
    "models",
    "outputs",
    "runs",
    "logs",
    "data",
    "vector_db",
    "checkpoints",
    "rodinia",
    "site-packages"
}

SOURCE_EXTENSIONS = {
    ".py",
    ".cu",
    ".cpp",
    ".c",
    ".java",
    ".ipynb",
    ".js",
    ".ts",
    ".jsx",
    ".tsx"
}

MAX_DIRECTORIES_PER_PROJECT = 60
MAX_SCAN_DEPTH = 2
MAX_COMPONENTS = 10
CACHE_DURATION = 300

_cache = None
_cache_time = 0
_cache_lock = threading.RLock()


def load_settings():

    with SETTINGS_PATH.open(
        "r",
        encoding="utf-8"
    ) as file:

        return json.load(file)


def is_excluded(path, excluded):

    return (
        path.name.casefold() in excluded
        or path.name.startswith(".")
        or path.is_symlink()
        or getattr(
            path,
            "is_junction",
            lambda: False
        )()
    )


def inspect_project(project_path, settings, *, workspace_entries=None):
    if workspace_entries is not None:
        from core.workspace.technology_detector import inspect
        return inspect(project_path,workspace_entries,settings["excluded_directories"],settings["intelligence"])


    root = Path(project_path).resolve()

    excluded = EXCLUDED_DIRECTORIES | {
        name.casefold()
        for name in settings.get(
            "excluded_directories",
            []
        )
    }

    max_depth = min(
        settings.get("max_scan_depth", 2),
        MAX_SCAN_DEPTH
    )

    frameworks = set()
    markers = set()
    components = []

    scanned = 0
    truncated = False

    for current, directories, files in os.walk(
        root,
        followlinks=False
    ):

        current = Path(current)

        depth = len(
            current.relative_to(root).parts
        )

        scanned += 1

        if scanned > MAX_DIRECTORIES_PER_PROJECT:

            truncated = True
            break

        entries = set(files) | set(directories)

        current_markers = (
            entries & PROJECT_MARKERS
        )

        directories[:] = [
            name
            for name in sorted(directories)
            if not is_excluded(
                current / name,
                excluded
            )
        ]

        if depth >= max_depth:
            directories[:] = []

        source_found = any(
            Path(name).suffix.lower()
            in SOURCE_EXTENSIONS
            for name in files
        )

        if not current_markers and not source_found:
            continue

        try:

            detected = detect_frameworks(current)

        except Exception:

            detected = []

        frameworks.update(detected)
        markers.update(current_markers)

        if current_markers or current == root:

            if len(components) < MAX_COMPONENTS:

                components.append({
                    "name": current.name,
                    "path": str(current),
                    "frameworks": detected,
                    "markers": sorted(current_markers)
                })

    if not frameworks and not markers:
        return None

    return {
        "name": root.name,
        "path": str(root),
        "frameworks": sorted(frameworks),
        "components": components,
        "git_repository": (root / ".git").exists(),
        "directories_scanned": scanned,
        "scan_truncated": truncated
    }


def discover_projects(force_refresh=False):

    global _cache
    global _cache_time

    with _cache_lock:

        now = time.monotonic()

        if (
            not force_refresh
            and _cache is not None
            and now - _cache_time < CACHE_DURATION
        ):

            print(
                "[DISCOVERY] Using cached projects",
                flush=True
            )

            return _cache

        settings = load_settings()

        excluded = EXCLUDED_DIRECTORIES | {
            name.casefold()
            for name in settings.get(
                "excluded_directories",
                []
            )
        }

        projects = []

        started = time.perf_counter()

        for root_path in settings.get(
            "project_roots",
            []
        ):

            root = Path(root_path).expanduser()

            if not root.is_dir():
                continue

            for directory in sorted(root.iterdir()):

                try:

                    if not directory.is_dir():
                        continue

                    if is_excluded(directory, excluded):
                        continue

                    print(
                        f"[DISCOVERY] Scanning {directory.name}",
                        flush=True
                    )

                    result = inspect_project(
                        directory,
                        settings
                    )

                    if result:
                        projects.append(result)

                except OSError as error:

                    print(
                        f"[DISCOVERY] Skipped: {error}",
                        flush=True
                    )

        _cache = projects
        _cache_time = time.monotonic()

        elapsed = time.perf_counter() - started

        print(
            f"[DISCOVERY] Found {len(projects)} projects "
            f"in {elapsed:.2f} seconds",
            flush=True
        )

        return projects


def workspace_root(name):
    """Resolve verified workspace locations only for authorized RAG operations."""
    from core.workspace.project_registry import lookup
    path = lookup(name,automatic=True)
    if path is None:
        from core.filesystem.filesystem_context import locate
        locate(name)
    return path


def discover_project_summary():

    projects = discover_projects()

    return {
        "total_projects": len(projects),
        "projects": [
            {
                "name": project["name"],
                "frameworks": project["frameworks"],
                "git_repository": project["git_repository"],
                "scan_truncated": project["scan_truncated"]
            }
            for project in projects
        ]
    }


if __name__ == "__main__":

    print(
        json.dumps(
            discover_projects(force_refresh=True),
            indent=4,
            ensure_ascii=False
        )
    )
