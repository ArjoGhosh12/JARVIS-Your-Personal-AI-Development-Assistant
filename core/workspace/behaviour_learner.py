from .pattern_analyzer import established
import json
import time
from collections import Counter

KINDS = {"modified","language","framework","editor","project","hour","workflow","switch","category","error","solution"}


def profile(db, cfg, names):
    explicit = {}
    hidden = set()
    for kind,value,state in db.execute("SELECT * FROM preferences"):
        if state=="explicit":
            explicit[kind] = value
        else:
            hidden.add((kind,value))
    result = [dict(kind=k,value=v,count=1,confidence=1,origin="explicit") for k,v in explicit.items()]
    if not cfg["enabled"]:
        return result
    counts, weights = Counter(), Counter()
    now = time.time()

    def add(kind,value,at):
        if kind in explicit or (kind,value) in hidden:
            return
        counts[kind,value] += 1
        weights[kind,value] += .5**(max(0,now-at)/2592000)

    for r in db.execute("SELECT * FROM sessions WHERE seconds>0 ORDER BY end DESC LIMIT 5000"):
        if r["project"] not in names:
            continue
        info,at = json.loads(r["info"]),r["end"]
        for kind in ("language","framework"):
            if cfg["learn_"+kind+"_preferences"]:
                for value in info[kind+"s"]:
                    add(kind,value,at)
        if cfg["learn_editor_preferences"]:
            add("editor",r["editor"],at)
        add("project",names[r["project"]],at)
        if info.get("source_edit"):
            add("modified",names[r["project"]],at)
        if cfg["learn_development_routines"]:
            add("hour",time.strftime("%H:00",time.localtime(r["start"])),at)
            add("workflow",r["editor"]+" / "+names[r["project"]],at)
        if cfg["learn_project_relationships"] and r["switched"] in names:
            add("switch",names[r["switched"]]+" -> "+names[r["project"]],at)
        tech = set(info["frameworks"])
        if tech & {"PyTorch","TensorFlow","OpenCV"}:
            add("category","ML / vision",at)
        if tech & {"React","Next.js","Django","Flask","FastAPI","Express.js","Laravel"}:
            add("category","web",at)
    for r in db.execute("SELECT * FROM solutions ORDER BY at DESC LIMIT 500"):
        if r["project"] in names:
            add("error",r["category"],r["at"])
            add("solution","memory "+str(r["memory"]),r["at"])
    result.extend(established(counts,weights,cfg))
    return result
