
from core import identity as brand
import sys
import keyboard

from PySide6.QtWidgets import QApplication

from desktop.floating_widget import FloatingOrion


def main():

    app = QApplication(sys.argv)
    from PySide6.QtGui import QIcon
    app.setWindowIcon(QIcon(str(brand.ICON)))

    app.setApplicationName(
        brand.NAME+" Floating Assistant"
    )

    app.setQuitOnLastWindowClosed(False)

    widget = FloatingOrion()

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
