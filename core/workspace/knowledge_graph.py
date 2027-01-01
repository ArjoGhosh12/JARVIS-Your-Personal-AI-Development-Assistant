"""Bounded local projection of the SQLite graph and preference evidence."""


def edges(db, cfg, names, patterns):
    if not cfg["enabled"]:
        return []
    result = []
    if cfg["connect_preferences"]:
        for p in patterns:
            result.append(dict(source="user", relation="USER_PREFERS_"+p["kind"].upper(),
                               target=p["value"], evidence=p["count"], confidence=p["confidence"]))
    for a,rel,b,n in db.execute("SELECT source,relation,target,count(*) FROM edges GROUP BY 1,2,3 LIMIT 1000"):
        if any(x.startswith("ws") and len(x)==34 and x not in names for x in (a,b)):
            continue
        if rel.startswith("PROJECT_USES"):
            enabled = cfg["connect_technologies"]
        elif rel=="PROJECT_RELATED_TO_PROJECT":
            enabled = cfg["connect_projects"]
        elif rel=="PROJECT_HAS_SESSION":
            enabled = cfg["connect_development_sessions"]
        else:
            enabled = cfg["connect_authorized_error_solutions"]
        if enabled:
            result.append(dict(source=names.get(a,a),relation=rel,target=names.get(b,b),
                               evidence=n,confidence=1))
    return result

