import time
import uuid


def event(task, state, detail=""):
    task["state"] = state
    task["events"].append(dict(state=state, detail=detail, at=time.time()))


def create_task(project, root, objective, scope):
    task = dict(id=uuid.uuid4().hex, project=project, root=str(root), objective=objective,
                scope=scope, events=[], patch=[], checkpoint=[], iterations=0,
                test={"status":"unexecuted"}, reports=[])
    event(task, "Created")
    return task
