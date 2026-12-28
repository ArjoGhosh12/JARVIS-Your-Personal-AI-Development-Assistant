"""Only controlled diagnostics may leave the capture worker."""
import re


def reason(exc,stage):
    if isinstance(exc,PermissionError) and exc.errno is None and re.fullmatch(
            r"[a-zA-Z .,-]{3,110}",str(exc)):
        return str(exc)
    if isinstance(exc,TimeoutError):
        return "Analysis timed out during "+stage.lower()
    return stage.title()+" failed ("+type(exc).__name__+"). Check focus and capture scope."
