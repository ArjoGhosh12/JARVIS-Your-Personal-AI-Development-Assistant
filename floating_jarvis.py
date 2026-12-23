
import sys
import keyboard

from PySide6.QtWidgets import QApplication

from desktop.floating_widget import FloatingJarvis


def main():

    app = QApplication(sys.argv)

    app.setApplicationName(
        "JARVIS Floating Assistant"
    )

    app.setQuitOnLastWindowClosed(False)

    widget = FloatingJarvis()

    widget.show()

    # Global keyboard shortcut

    hotkey = keyboard.add_hotkey(

        "ctrl+alt+j",

        lambda: widget.toggle_requested.emit()

    )

    try:

        return app.exec()

    finally:

        keyboard.remove_hotkey(hotkey)


if __name__ == "__main__":

    sys.exit(main())
