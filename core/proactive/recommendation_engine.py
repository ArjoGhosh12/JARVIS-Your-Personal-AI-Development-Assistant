import json
from datetime import datetime
from .rule_engine import RULES


def quiet(cfg, now):
    t = datetime.fromtimestamp(now).strftime("%H:%M")
    a, b = cfg["start"], cfg["end"]
    return cfg["enabled"] and (a <= t < b if a < b else t >= a or t < b)


def describe(row):
    event = dict(row)
    message, action, priority, _ = RULES[event["type"]]
    event.update(evidence=json.loads(event.pop("metadata")), explanation=message,
                 suggested_action=action, priority=priority, operation="recheck")
    return event
