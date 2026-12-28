import hashlib
import json
import os
import re
from functools import lru_cache
from pathlib import Path, PureWindowsPath

from core.developer.codebase_analyzer import EXCLUDED_DIRECTORIES, SOURCE_EXTENSIONS, is_sensitive
from core.project_manager import BASE_DIR, load_projects
from core.developer.discovery import is_excluded, load_settings

CFG = json.loads((BASE_DIR / "config/engineering_settings.json").read_text())
LIMIT = CFG["repository"]["maximum_file_size_bytes"]
EXCLUDE = EXCLUDED_DIRECTORIES | set(load_settings()["excluded_directories"]) | {"storage", "vendor", "target", "coverage", "cache"}
CONFIG = {"pyproject.toml", "requirements.txt", "package.json", "pytest.ini", "setup.cfg"}
SECRET = re.compile(r"(?i)password|passwd|api[ _-]?key|secret|credential|token|authorization|private[ _-]?key|bearer |://[^/\s]+@|(?:sk-|gsk_|ghp_|AKIA)\S{8,}|[A-Za-z0-9+/=_-]{40,}")


def require(ok, message="Outside permitted scope"):
    if not ok:
        raise ValueError(message)


@lru_cache(maxsize=256)
def sensitive_variable(key):
    return bool(SECRET.search(key) or key.upper().endswith("_KEY"))


def safe(text):
    if SECRET.search(text) or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\u202a-\u202e\u2066-\u2069]", text):
        return False
    return not any(value in text for key, value in os.environ.items()
                   if len(value) >= 8 and sensitive_variable(key))


def identity(path):
    stat = path.stat()
    return [stat.st_dev, stat.st_ino, stat.st_ctime_ns, stat.st_mtime_ns]


def redact(text):
    return "\n".join(line if safe(line) else "[withheld]" for line in text.splitlines())


def digest(data):
    return hashlib.sha256(data).hexdigest() if data is not None else None


def plain(path):
    try:
        stat = path.lstat()
        require(not path.is_symlink() and not getattr(stat, "st_file_attributes", 0) & 1024)
        require(path.is_dir() or (path.is_file() and stat.st_nlink == 1))
    except FileNotFoundError:
        return False
    return True


def root_for(name):
    path = Path(load_projects()[name]["path"]).expanduser()
    require(path.is_absolute() and not path.drive.startswith("\\") and ".." not in path.parts)
    for part in (*reversed(path.parents), path):
        require(plain(part))
    require(path.is_dir() and path != Path.home() and path.parent != path and not is_excluded(path, EXCLUDE))
    return path.resolve(strict=True)


def target(root, name, directory=False):
    require(0 < len(name) <= 240 and safe(name))
    require(plain(root) and root.resolve() == root)
    path = root
    for part in name.split("/"):
        require(re.fullmatch(r"[\w-][\w. -]*", part) and not part.endswith((" ", "."))
                and not PureWindowsPath(part).is_reserved() and part.lower() not in EXCLUDE
                and not is_sensitive(Path(part)))
        path /= part
        exists = plain(path)
        if directory or path != root / name:
            require(exists and path.is_dir())
            require(not (path / ".git").exists(), "Nested repository")
    if not directory:
        require(path.suffix.lower() in SOURCE_EXTENSIONS or path.name in CONFIG)
        require(not exists or path.is_file())
    require(path.resolve().is_relative_to(root))
    return path


def read(root, name):
    path = target(root, name)
    if not path.exists():
        return None
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    require(len(data) <= LIMIT and safe(data.decode("utf-8-sig")), "Sensitive or unsupported content")
    return data
