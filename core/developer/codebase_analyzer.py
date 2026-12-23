
import os
from pathlib import Path
from collections import Counter

from core.developer.git_manager import resolve_project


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
    "data",
    "models",
    "weights",
    "outputs",
    "runs",
    "logs",
    "checkpoints",
    "vector_db",
    "site-packages"
}

SOURCE_EXTENSIONS = {
    ".py", ".js", ".jsx", ".ts", ".tsx",
    ".html", ".css", ".java", ".c", ".cpp",
    ".h", ".hpp", ".cu", ".cuh", ".sql",
    ".md", ".go", ".rs"
}

SENSITIVE_KEYWORDS = {
    "secret",
    "credential",
    "password",
    "private_key",
    "api_key",
    "token"
}

MAX_FILES = 2000
MAX_FILE_BYTES = 200000


def get_project_root(project):

    result = resolve_project(project)

    if isinstance(result, dict):

        if not result.get("path"):
            raise ValueError("Project not found.")

        result = result["path"]

    root = Path(result).resolve()

    if not root.is_dir():
        raise ValueError("Invalid project directory.")

    return root


def is_sensitive(path):

    name = path.name.casefold()

    return (
        name.startswith(".env")
        or any(
            keyword in name
            for keyword in SENSITIVE_KEYWORDS
        )
    )


def is_link(path):

    return (
        path.is_symlink()
        or (
            hasattr(path, "is_junction")
            and path.is_junction()
        )
    )


def source_files(root):

    count = 0

    for current, directories, files in os.walk(
        root,
        followlinks=False
    ):

        current = Path(current)

        directories[:] = sorted([
            directory
            for directory in directories
            if directory.casefold()
            not in EXCLUDED_DIRECTORIES
            and not directory.startswith(".")
            and not is_link(current / directory)
        ])

        for filename in sorted(files):

            path = current / filename

            if path.suffix.lower() not in SOURCE_EXTENSIONS:
                continue

            if is_sensitive(path) or is_link(path):
                continue

            try:

                path.resolve().relative_to(root)

                if path.stat().st_size > MAX_FILE_BYTES:
                    continue

            except (OSError, ValueError):
                continue

            yield path

            count += 1

            if count >= MAX_FILES:
                return


def inspect_project_structure(project):

    try:

        root = get_project_root(project)

        files = list(source_files(root))

        extensions = Counter(
            path.suffix.lower()
            for path in files
        )

        directories = Counter(
            str(path.parent.relative_to(root))
            for path in files
        )

        return {
            "success": True,
            "project": root.name,
            "total_source_files": len(files),
            "scan_limit_reached": len(files) >= MAX_FILES,
            "file_types": dict(extensions),
            "directories": dict(
                directories.most_common(20)
            ),
            "source_files": [
                path.relative_to(root).as_posix()
                for path in files[:50]
            ]
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }


def search_project_code(project, query, limit=20):

    try:

        root = get_project_root(project)

        query = query.strip().casefold()

        if not query:
            raise ValueError("Search query is empty.")

        limit = max(1, min(int(limit), 50))

        matches = []

        for path in source_files(root):

            try:

                content = path.read_text(
                    encoding="utf-8",
                    errors="replace"
                )

            except OSError:
                continue

            for line_number, line in enumerate(
                content.splitlines(),
                start=1
            ):

                if query not in line.casefold():
                    continue

                matches.append({
                    "file": path.relative_to(root).as_posix(),
                    "line": line_number,
                    "content": line.strip()[:250]
                })

                if len(matches) >= limit:
                    break

            if len(matches) >= limit:
                break

        return {
            "success": True,
            "project": root.name,
            "query": query,
            "total_matches": len(matches),
            "matches": matches
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }


def read_project_source(project, file):

    try:

        root = get_project_root(project)

        path = (root / file).resolve()

        path.relative_to(root)

        allowed_files = {
            item.resolve()
            for item in source_files(root)
        }

        if path not in allowed_files:

            raise ValueError(
                "File is excluded, sensitive, "
                "unsupported or outside scan limits."
            )

        with path.open(
            encoding="utf-8",
            errors="replace"
        ) as stream:

            content = stream.read(8001)

        return {
            "success": True,
            "project": root.name,
            "file": path.relative_to(root).as_posix(),
            "truncated": len(content) > 8000,
            "content": content[:8000]
        }

    except Exception as error:

        return {
            "success": False,
            "error": str(error)
        }


def find_project_todos(project):

    todos = search_project_code(
        project,
        "TODO",
        limit=20
    )

    fixmes = search_project_code(
        project,
        "FIXME",
        limit=20
    )

    return {
        "success": (
            todos.get("success", False)
            and fixmes.get("success", False)
        ),
        "todos": todos,
        "fixmes": fixmes
    }
