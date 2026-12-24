

from contextlib import ExitStack
import keyboard
import threading


def request_approval(timeout=30):

    event = threading.Event()

    result = {"approved": False}

    lock = threading.Lock()

    def decide(approved):
        with lock:
            if not event.is_set():
                result["approved"] = approved
                event.set()

    def approve():
        decide(True)

    def reject():

        decide(False)

    with ExitStack() as cleanup:
        for keys, callback in (("ctrl+shift+y", approve), ("ctrl+shift+n", reject)):
            hotkey = keyboard.add_hotkey(keys, callback)
            cleanup.callback(keyboard.remove_hotkey, hotkey)

        print("\nAuthorization required.")
        print("CTRL + SHIFT + Y : Approve")
        print("CTRL + SHIFT + N : Reject")

        completed = event.wait(timeout)

        return completed and result["approved"]
