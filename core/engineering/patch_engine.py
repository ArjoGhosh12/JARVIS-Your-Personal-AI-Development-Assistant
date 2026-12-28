import codecs
import difflib
from pydantic import BaseModel, ConfigDict, Field
from .execution_policy import CFG, LIMIT, digest, read, require, safe, target
from .git_agent import clean


class Change(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    path: str
    before: str = Field(max_length=LIMIT)
    after: str = Field(min_length=1, max_length=LIMIT)


class Patch(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    changes: list[Change] = Field(min_length=1, max_length=CFG["code_generation"]["maximum_files_per_patch"])


def build(root, proposal, scope):
    changes, seen, total = [], set(), 0
    for item in Patch.model_validate(proposal).changes:
        name = item.path
        require(name in scope and name.casefold() not in seen)
        seen.add(name.casefold())
        old = read(root, name)
        require(old is not None or CFG["file_editing"]["allow_file_creation"])
        clean(root, name, old)
        source = (old or b"").decode("utf-8-sig")
        newline = "\r\n" if "\r\n" in source else "\n"
        before, after = (s.replace("\r\n", "\n").replace("\n", newline)
                         for s in (item.before, item.after))
        require((before and source.count(before) == 1) or (not before and not source),
                "Expected one exact match")
        result = source.replace(before, after, 1)
        require(result != source and safe(result) and result.strip() and "\r" not in after.replace("\r\n", ""))
        new = (codecs.BOM_UTF8 if (old or b"").startswith(codecs.BOM_UTF8) else b"") + result.encode()
        require(len(new) <= LIMIT)
        lines = list(difflib.unified_diff(source.splitlines(True), result.splitlines(True),
                                          "a/"+name if old is not None else "/dev/null", "b/"+name))
        total += sum(line.startswith(("+", "-")) for line in lines[2:])
        require(total <= CFG["code_generation"]["maximum_changed_lines"], "Patch too large")
        diff = "".join(line if line.endswith("\n") else line+"\n\\ No newline at end of file\n" for line in lines)
        changes.append(dict(path=name, original=digest(old), updated=digest(new),
                            content=new.hex(), diff=diff))
    return changes
