from .task_manager import event


def recover(store):
    for row in store.sessions(recovery=True):
        task = store.get(row["id"])
        task.pop("approval", None)
        task.pop("disclosure", None)
        event(task, "Failed", "Interrupted. Inspect checkpoints before continuing manually.")
        store.save(task)


def public_view(task):
    """Only operate on a detached database snapshot."""
    for item in task["patch"]:
        item.pop("content")
    for item in task["checkpoint"]:
        item.pop("backup")
    return task
