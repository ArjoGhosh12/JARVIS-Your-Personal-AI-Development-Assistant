from pathlib import Path


def identity(path):
    s = path.stat()
    if not s.st_ino:
        raise OSError("No stable file identity")
    return f"{s.st_dev}:{s.st_ino}:{getattr(s,'st_birthtime_ns',0)}"


def absent(path, roots):
    # A missing parent or volume is insufficient evidence of deletion.
    path = Path(path)
    if not any(path != root and path.is_relative_to(root) and root.is_dir() for root in roots):
        return False
    try:
        path.lstat()
    except FileNotFoundError:
        for parent in path.parents:
            try:
                return parent.stat() is not None
            except FileNotFoundError:
                continue
        return False
    return False

