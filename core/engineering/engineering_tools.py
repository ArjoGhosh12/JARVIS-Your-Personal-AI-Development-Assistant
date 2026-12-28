"""Local dashboard actions only. No model-callable execution tools."""
from .execution_policy import CFG, require


def dispatch(agent, body):
    require(CFG["enabled"])
    key = body.id
    if body.action == "create":
        key = agent.create(body.project, body.objective, body.scope)
    elif body.action == "cancel":
        agent.cancel(key)
    else:
        require((body.action == "patch") == (body.patch is not None))
        agent.submit(key, body.action, body.token, body.patch.model_dump() if body.patch else None)
    return key
