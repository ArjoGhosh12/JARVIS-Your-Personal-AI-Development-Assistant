from collections import Counter


def activity(db,projects,names):
    timeline = []
    totals = Counter()
    usage = {k:Counter() for k in ("languages","frameworks","editors")}
    import json
    for r in db.execute("SELECT * FROM sessions ORDER BY end DESC LIMIT 5000"):
        if r["project"] not in names:
            continue
        seconds = r["seconds"]
        totals[r["project"]] += seconds
        info = json.loads(r["info"])
        if seconds:
            for key in ("languages","frameworks"):
                for value in info[key]:
                    usage[key][value] += int(seconds)
            usage["editors"][r["editor"]] += int(seconds)
        timeline.append(dict(project=names[r["project"]],editor=r["editor"],
                             start=r["start"],end=r["end"],seconds=int(seconds)))
    for p in projects:
        p["seconds"] = int(totals[p["id"]])
    return timeline,usage

