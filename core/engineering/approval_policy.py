import json
import secrets
import time
from .execution_policy import digest, require


def fingerprint(task, action):
    fields = {key:task.get(key) for key in (
        "id","project","root","objective","scope","plan","patch","checkpoint","disclosure","evidence")}
    return digest(json.dumps([action, fields], sort_keys=True).encode())


def issue(task, action):
    task["approval"] = dict(id=secrets.token_hex(16), action=action,
                            fingerprint=fingerprint(task, action), expires=time.time()+300)


def consume(task, token, save, prompt):
    record = task.pop("approval")
    save()
    action = record["action"]

    def valid():
        return (secrets.compare_digest(record["id"], token) and time.time() < record["expires"]
                and record["fingerprint"] == fingerprint(task, action))

    require(valid(), "Expired or mismatched proposal")
    deadline = time.monotonic()+30
    require(prompt() and time.monotonic() < deadline and valid(), "Approval denied or expired")
    return action
