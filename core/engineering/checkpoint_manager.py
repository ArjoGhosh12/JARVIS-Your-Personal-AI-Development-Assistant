from .execution_policy import digest, identity, read, require
from .git_agent import clean
from .file_editor import write


def apply(task, root, save, check):
    checkpoint = []
    for change in task["patch"]:
        check()
        name = change["path"]
        old = read(root, name)
        require(digest(old) == change["original"], "File changed during review")
        clean(root, name, old)
        checkpoint.append(dict(path=name, original=digest(old), updated=change["updated"],
                               existed=old is not None, backup=old.hex() if old is not None else None,
                               status="prepared"))
    task["checkpoint"] = checkpoint
    save()
    for entry, change in zip(checkpoint, task["patch"]):
        check()
        data = bytes.fromhex(change["content"])
        require(digest(data) == entry["updated"])
        write(root, entry["path"], entry["original"], data)
        entry["identity"] = identity(root / entry["path"])
        entry["status"] = "applied"
        task["evidence"]["sample"][entry["path"]] = entry["updated"]
        save()
