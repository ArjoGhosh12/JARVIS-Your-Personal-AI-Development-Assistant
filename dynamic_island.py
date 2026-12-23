
import sys
import keyboard

from PySide6.QtWidgets import QApplication

from desktop.dynamic_island_widget import DynamicIsland


def main():

    app = QApplication(sys.argv)

    app.setApplicationName(
        "JARVIS Dynamic Island"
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

    sys.exit(main())
