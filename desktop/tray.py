
from core import identity as brand
import pystray
from desktop.productivity import open_productivity

from PIL import Image
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


class OrionTray:

    def __init__(self, window, manager):

        self.window = window
        self.manager = manager

        image = Image.open(
            brand.ICON
        ).convert("RGBA")

        self.icon = pystray.Icon(

            brand.NAME,

            image,

            brand.TITLE,

            menu=pystray.Menu(

                pystray.MenuItem(
                    "Open "+brand.NAME,
                    self.show,
                    default=True
                ),

                pystray.MenuItem(
                    "Hide "+brand.NAME,
                    self.hide
                ),

                pystray.MenuItem("Productivity", lambda: open_productivity()),
                pystray.Menu.SEPARATOR,

                pystray.MenuItem(
                    "Start voice engine",
                    self.start_voice
                ),

                pystray.MenuItem(
                    "Stop voice engine",
                    self.stop_voice
                ),

                pystray.Menu.SEPARATOR,

                pystray.MenuItem(
                    "Exit "+brand.NAME,
                    self.exit
                )

            )

        )

    def show(self, icon, item):

        self.window.show()
        self.window.restore()

    def hide(self, icon, item):

        self.window.hide()

    def start_voice(self, icon, item):

        self.manager.start_voice_engine()

    def stop_voice(self, icon, item):

        self.manager.stop_voice_engine()

    def exit(self, icon, item):

        self.icon.stop()
        self.window.destroy()

    def start(self):

        self.icon.run_detached()

    def stop(self):

        self.icon.stop()
