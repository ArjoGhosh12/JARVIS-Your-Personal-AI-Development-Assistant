"""No shell, model handlers or writable system/developer tools are reachable here."""
DIAGNOSTICS = frozenset({"system","projects","git","services","tasks","context"})


def diagnostic(source, callback):
    if source not in DIAGNOSTICS:
        raise ValueError("Unknown monitor")
    return callback()
