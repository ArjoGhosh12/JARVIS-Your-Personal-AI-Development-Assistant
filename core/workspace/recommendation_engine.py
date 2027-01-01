import time


def suggestions(cfg, timeline, active, patterns):
    if not cfg["enabled"]:
        return []
    result = []
    if cfg["suggest_recent_projects"]:
        last = next((s for s in timeline if s["seconds"] and
                     (not active or s["project"]==active)),None)
        if last:
            result.append("Resume "+last["project"]+" in "+last["editor"]+"? Last active "+
                          time.strftime("%b %d %H:%M",time.localtime(last["end"])))
    if cfg["suggest_development_workflows"]:
        result.extend(["Consider "+p["value"] for p in patterns if p["kind"] in {"workflow","switch"}
                       and (not active or active in p["value"])][:3])
    return result

