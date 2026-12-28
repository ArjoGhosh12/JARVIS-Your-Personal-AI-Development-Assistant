
from core import identity as brand
import sys
import keyboard

from PySide6.QtWidgets import QApplication

from desktop.dynamic_island_widget import DynamicIsland


def main():

    app = QApplication(sys.argv)
    from PySide6.QtGui import QIcon
    app.setWindowIcon(QIcon(str(brand.ICON)))

    app.setApplicationName(
        brand.ISLAND
    )

    app.setQuitOnLastWindowClosed(False)

    island = DynamicIsland()

    island.show()

    hotkey = keyboard.add_hotkey(
        "ctrl+alt+j",
        island.toggle_requested.emit
    )

    try:

        return app.exec()

    finally:

        keyboard.remove_hotkey(hotkey)


if __name__ == "__main__":

    from desktop.session_lock import SessionLock
    owner = SessionLock(r"Local\ArjoOrionIsland")
    try:
        if owner.acquired:
            sys.exit(main())
    finally:
        owner.close()
