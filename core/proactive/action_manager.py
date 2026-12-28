from core import identity as brand
from threading import Lock
from time import monotonic


def ask():
    from core.approval import request_approval
    return request_approval(timeout=30)


class Approvals:
    """One immutable proposal per local hotkey prompt. No client-supplied callbacks."""
    def __init__(self, prompt=ask, clock=monotonic):
        self.prompt, self.clock = prompt, clock
        self.lock = Lock()

    def run(self, operation, args, perform):
        if operation not in ("configure","erase_usage","recheck","dismiss","reject","snooze"):
            return False
        if not self.lock.acquire(False):
            return False
        try:
            deadline = self.clock()+30
            bound = tuple(sorted(args.items()))
            print(brand.NAME+" Intelligence approval", operation, bound, flush=True)
            if self.prompt() and self.clock()<deadline:
                return perform(**dict(bound))
            return False
        finally:
            self.lock.release()
