import os
import tempfile
from .execution_policy import target, read, require, digest


def write(root, name, expected, data):
    path = target(root, name)
    if data is None:
        require(expected and digest(read(root, name)) == expected, "Rollback conflict")
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = stream.name
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        except Exception:
            stream.close()
            os.unlink(temp)
            raise
    try:
        require(digest(read(root, name)) == expected, "File changed during review")
        if expected is None:
            if os.name == "nt":
                os.rename(temp, path)
            else:
                os.link(temp, path)
        else:
            os.chmod(temp, path.stat().st_mode)
            os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
