from .execution_policy import digest, identity, read, require
from .git_agent import clean
from .file_editor import write


def restore(task, root, save, check):
    entries = [e for e in task["checkpoint"] if e["status"] == "applied"]
    require(entries)
    for entry in entries:
        check()
        require(digest(read(root, entry["path"])) == entry["updated"], "Rollback conflict")
        require(identity(root / entry["path"]) == entry["identity"], "Rollback conflict")
        clean(root, entry["path"], bytes.fromhex(entry["backup"]) if entry["existed"] else None)
    for entry in reversed(entries):
        check()
        data = bytes.fromhex(entry["backup"]) if entry["existed"] else None
        require(digest(data) == entry["original"])
        require(identity(root / entry["path"]) == entry["identity"], "Rollback conflict")
        write(root, entry["path"], entry["updated"], data)
        entry["status"] = "restored"
        task["evidence"]["sample"][entry["path"]] = entry["original"]
        save()
