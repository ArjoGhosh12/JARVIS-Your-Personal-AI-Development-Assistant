
import keyboard
import threading


def request_approval(timeout=30):

    event = threading.Event()

    result = {"approved": False}

    def approve():

        result["approved"] = True

        event.set()

    def reject():

        result["approved"] = False

        event.set()

    approve_hotkey = keyboard.add_hotkey(
        "ctrl+shift+y",
        approve
    )

    reject_hotkey = keyboard.add_hotkey(
        "ctrl+shift+n",
        reject
    )

    print("\nAuthorization required.")
    print("CTRL + SHIFT + Y : Approve")
    print("CTRL + SHIFT + N : Reject")

    try:

        completed = event.wait(timeout)

        return completed and result["approved"]

    finally:

        keyboard.remove_hotkey(approve_hotkey)
        keyboard.remove_hotkey(reject_hotkey)
