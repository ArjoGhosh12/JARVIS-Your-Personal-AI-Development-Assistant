from .behaviour_learner import profile


def developer_profile(ws,names):
    patterns = profile(ws.db,ws.cfg["behaviour_learning"],names)
    if ws.live:
        # Fetch only these explicit preferences for authenticated local requests.
        from core.memory.preference_manager import preference_manager
        for kind in ("editor","language","framework"):
            saved = preference_manager.get_preference("preferred_"+kind)
            if saved.get("found") and isinstance(saved["value"],str):
                patterns = [p for p in patterns if p["kind"]!=kind]
                patterns.insert(0,dict(kind=kind,value=saved["value"],origin="memory",count=1,confidence=1))
    return patterns

