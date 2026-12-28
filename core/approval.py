

from contextlib import ExitStack
import keyboard
import threading
import secrets
import time
import re


def spoken_decision(text):
    phrase = re.sub(r"[.!?]+$", "", " ".join(text.casefold().split()))
    return {"approved": True, "not approved": False}.get(phrase)


_guard = threading.Lock()
_remote = None


def voice_prompt():
    with _guard:
        if _remote and time.monotonic() < _remote[1]:
            return _remote[0]
    return ""


def submit_voice(token, text):
    decision = spoken_decision(text)
    with _guard:
        if (decision is None or not _remote or time.monotonic() >= _remote[1]
                or not secrets.compare_digest(token.encode(), _remote[0].encode())):
            return False
        return _remote[2](decision)


def request_approval(timeout=30, *, listen=None, engineering=False, cancel=None):
    global _remote
    deadline = time.monotonic() + timeout

    event = threading.Event()

    result = {"approved": False}

    lock = threading.Lock()

    def decide(approved):
        with lock:
            if not event.is_set() and time.monotonic() < deadline and not (cancel and cancel.is_set()):
                result["approved"] = approved
                event.set()
                return True
            return False

    def approve():
        decide(True)

    def reject():

        decide(False)

    with ExitStack() as cleanup:
        for keys, callback in (("ctrl+shift+y", approve), ("ctrl+shift+n", reject)):
            try:
                hotkey = keyboard.add_hotkey(keys, callback)
            except Exception:
                print("Shortcut unavailable:", keys)
            else:
                cleanup.callback(keyboard.remove_hotkey, hotkey)

        print("\nAuthorization required.")
        print("CTRL + SHIFT + Y : Approve")
        print("CTRL + SHIFT + N : Reject")

        if engineering:
            with _guard:
                if _remote is not None:
                    return False
                _remote = (secrets.token_hex(24), deadline, decide)
        try:
            if listen and not event.is_set():
                try:
                    answer = spoken_decision(listen(event.is_set) or "")
                    if answer is not None:
                        decide(answer)
                except Exception:
                    print("Voice unavailable. Use the keyboard shortcuts.")
            while not event.is_set():
                remaining = deadline-time.monotonic()
                if remaining <= 0 or (cancel and cancel.is_set()):
                    return False
                event.wait(min(.1, remaining) if cancel else remaining)
            return result["approved"] and not (cancel and cancel.is_set())
        finally:
            if engineering:
                with _guard:
                    _remote = None
