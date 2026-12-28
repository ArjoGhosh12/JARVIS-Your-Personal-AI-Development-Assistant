import difflib
import subprocess
from core.developer.git_manager import inspect_registered as git
from .execution_policy import plain, require, safe, read, LIMIT


def original(root, name, *, review=False):
    require(plain(root / ".git") and (root / ".git").is_dir(), "Existing files require Git")
    head = git(root, "ls-tree", "-z", "HEAD", "--", name)
    index = git(root, "ls-files", "-s", "-z", "--", name)
    require(head.count(b"\0") == 1, "Untracked or missing file")
    mode, kind, oid = head.split(b"\t")[0].split()
    require(kind == b"blob" and mode in (b"100644", b"100755"))
    staged = index != mode+b" "+oid+b" 0\t"+name.encode()+b"\0"
    require(review or not staged, "Staged changes")
    require(int(git(root, "cat-file", "-s", oid.decode())) <= LIMIT)
    blob = git(root, "cat-file", "blob", oid.decode())
    return (blob, staged) if review else blob


def clean(root, name, data):
    if data is None:
        if plain(root / ".git"):
            require(not git(root, "ls-files", "-z", "--", name)
                    and not git(root, "ls-tree", "HEAD", "--", name), "Tracked deletion")
        return
    base = original(root, name)
    require(data == base or (b"\r" not in base and data == base.replace(b"\n", b"\r\n")),
            "Uncommitted changes")


def inspect(root, files, check):
    info = {"scope": "Sampled files only. Staged changes are protected."}
    if not plain(root / ".git") or not (root / ".git").is_dir():
        return info
    try:
        info["history"] = git(root, "log", "-6", "--format=%h %as").decode()
        branch = git(root, "symbolic-ref", "--short", "HEAD").decode().strip()
        info["branch"] = branch if safe(branch) else "[withheld]"
    except subprocess.SubprocessError:
        pass
    info["status"] = {}
    changes = {}
    for name in files[:6]:
        check()
        try:
            data = read(root, name)
            if data is None:
                continue
            blob, staged = original(root, name, review=True)
            before = blob.decode("utf-8-sig")
            if not safe(before):
                continue
            after = data.decode("utf-8-sig")
            diff = "\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(),
                                                  name, name, lineterm=""))
            info["status"][name] = "staged" if staged else ("modified" if diff else "clean")
            if diff:
                changes[name] = diff[:4000]
        except (ValueError, OSError, subprocess.SubprocessError):
            info["status"][name] = "staged, untracked or unavailable"
    info["diff"] = changes
    return info
