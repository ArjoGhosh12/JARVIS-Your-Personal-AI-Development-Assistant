
import json
import math
import webbrowser
import subprocess
from pathlib import Path

from PySide6.QtCore import (
    Qt,
    QTimer,
    QRectF,
    QUrl,
    Signal,
    QVariantAnimation,
    QEasingCurve
)

from PySide6.QtGui import (
    QPainter,
    QColor,
    QPen,
    QFont
)

from PySide6.QtWidgets import (
    QWidget,
    QApplication,
    QMenu
)

from PySide6.QtNetwork import (
    QNetworkAccessManager,
    QNetworkRequest,
    QNetworkReply
)


BASE_URL = "http://127.0.0.1:8765"

COLORS = {
    "INITIALIZING": "#a78bfa",
    "STANDBY": "#56e6ff",
    "LISTENING": "#35ff9e",
    "TRANSCRIBING": "#a78bfa",
    "THINKING": "#ffc857",
    "SPEAKING": "#56e6ff",
    "EXECUTING": "#ff9f43",
    "AWAITING APPROVAL": "#ff6961",
    "OFFLINE": "#64748b"
}

SIZES = {
    "INITIALIZING": (300, 110),
    "STANDBY": (190, 38),
    "LISTENING": (360, 125),
    "TRANSCRIBING": (320, 110),
    "THINKING": (320, 110),
    "SPEAKING": (420, 180),
    "EXECUTING": (360, 130),
    "AWAITING APPROVAL": (420, 150),
    "OFFLINE": (190, 38)
}


class DynamicIsland(QWidget):

    toggle_requested = Signal()

    def __init__(self):

        super().__init__()

        self.status = "STANDBY"
        self.message = ""
        self.user_text = ""
        self.assistant_text = ""

        self.angle = 0
        self.phase = 0

        self.request_pending = False
        self.enabled = True
        self.manual_expanded = False

        self.setWindowTitle("JARVIS Dynamic Island")

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_ShowWithoutActivating
        )

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.resize(190, 38)

        # Smooth expansion animation

        self.animation = QVariantAnimation(self)

        self.animation.setDuration(350)

        self.animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.animation.valueChanged.connect(
            self.apply_animation
        )

        # Reactor animation

        self.render_timer = QTimer(self)

        self.render_timer.timeout.connect(
            self.animate
        )

        self.render_timer.start(33)

        # Backend connection

        self.network = QNetworkAccessManager(self)

        self.network.finished.connect(
            self.handle_response
        )

        self.poll_timer = QTimer(self)

        self.poll_timer.timeout.connect(
            self.fetch_state
        )

        self.poll_timer.start(500)

        self.toggle_requested.connect(
            self.toggle_visibility
        )

        self.position_island()

        self.fetch_state()

    # ==========================================
    # POSITIONING
    # ==========================================

    def position_island(self):

        screen = QApplication.primaryScreen()

        if screen is None:
            return

        geometry = screen.availableGeometry()

        x = (
            geometry.x()
            + (geometry.width() - self.width()) // 2
        )

        y = geometry.y() + 5

        self.move(x, y)

    # ==========================================
    # EXPANSION ANIMATION
    # ==========================================

    def resize_island(self, width, height):

        from PySide6.QtCore import QSize

        target = QSize(width, height)

        self.animation.stop()

        self.animation.setStartValue(
            self.size()
        )

        self.animation.setEndValue(target)

        self.animation.start()

    def apply_animation(self, size):

        self.resize(size)

        self.position_island()

        self.update()

    def set_status(self, status):

        if status == self.status:
            return

        self.status = status

        self.manual_expanded = False

        width, height = SIZES.get(
            status,
            (320, 110)
        )

        self.resize_island(width, height)

    def animate(self):

        speed = {
            "STANDBY": 0.5,
            "LISTENING": 2,
            "THINKING": 3,
            "SPEAKING": 2,
            "EXECUTING": 3,
            "OFFLINE": 0
        }.get(self.status, 1)

        self.angle = (
            self.angle + speed
        ) % 360

        self.phase += 0.15

        if self.isVisible():
            self.update()

    # ==========================================
    # DRAW DYNAMIC ISLAND
    # ==========================================

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        width = self.width()
        height = self.height()

        color = QColor(
            COLORS.get(
                self.status,
                "#56e6ff"
            )
        )

        # Main black island

        painter.setPen(
            QPen(QColor(40, 60, 70), 1)
        )

        painter.setBrush(
            QColor(3, 6, 9, 250)
        )

        painter.drawRoundedRect(
            QRectF(
                1, 1,
                width - 2,
                height - 2
            ),
            19,
            19
        )

        # Animated reactor

        painter.save()

        painter.translate(22, 19)

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

        painter.setPen(
            QPen(color, 1)
        )

        painter.drawEllipse(
            QRectF(-13, -13, 26, 26)
        )

        painter.rotate(self.angle)

        painter.setPen(
            QPen(color, 2)
        )

        for start in (0, 120, 240):

            painter.drawArc(
                QRectF(-10, -10, 20, 20),
                start * 16,
                80 * 16
            )

        painter.setBrush(color)

        painter.drawEllipse(
            QRectF(-3, -3, 6, 6)
        )

        painter.restore()

        # JARVIS label

        painter.setPen(color)

        painter.setFont(
            QFont(
                "Consolas",
                10,
                QFont.Weight.Bold
            )
        )

        painter.drawText(
            QRectF(42, 0, 75, 38),
            Qt.AlignmentFlag.AlignVCenter,
            "JARVIS"
        )

        # Status label

        painter.setFont(
            QFont("Consolas", 8)
        )

        painter.drawText(
            QRectF(
                112, 0,
                max(0, width - 125),
                38
            ),
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter,
            self.status
        )

        # Expanded content

        if height > 80:

            self.draw_waveform(
                painter,
                color
            )

            self.draw_message(
                painter,
                color
            )

        painter.end()

    # ==========================================
    # ANIMATED WAVEFORM
    # ==========================================

    def draw_waveform(self, painter, color):

        bars = 37
        spacing = 6

        start_x = (
            self.width()
            - (bars - 1) * spacing
        ) / 2

        center_y = 56

        painter.setPen(
            QPen(
                color,
                2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap
            )
        )

        active = self.status in (
            "LISTENING",
            "SPEAKING",
            "THINKING",
            "TRANSCRIBING"
        )

        for i in range(bars):

            amplitude = 3

            if active:

                envelope = math.sin(
                    math.pi * i / (bars - 1)
                )

                amplitude += (
                    abs(
                        math.sin(
                            self.phase + i * 0.45
                        )
                    )
                    * 12
                    * envelope
                )

            x = start_x + i * spacing

            painter.drawLine(
                QPointF(x, center_y - amplitude),
                QPointF(x, center_y + amplitude)
            )

    # ==========================================
    # CONVERSATION DISPLAY
    # ==========================================

    def draw_message(self, painter, color):

        text = self.message

        if self.status == "SPEAKING":

            text = (
                self.assistant_text
                or self.message
            )

        elif self.status in (
            "THINKING",
            "TRANSCRIBING"
        ):

            text = (
                self.user_text
                or self.message
            )

        elif self.manual_expanded:

            text = (
                self.assistant_text
                or "Awaiting your instructions, sir."
            )

        painter.setPen(
            QColor("#d4e4eb")
        )

        painter.setFont(
            QFont("Segoe UI", 10)
        )

        painter.drawText(
            QRectF(
                18,
                80,
                self.width() - 36,
                max(0, self.height() - 90)
            ),
            Qt.AlignmentFlag.AlignHCenter
            | Qt.AlignmentFlag.AlignTop
            | Qt.TextFlag.TextWordWrap,
            text[:300]
        )

    # ==========================================
    # BACKEND SYNCHRONIZATION
    # ==========================================

    def fetch_state(self):

        if self.request_pending:
            return

        self.request_pending = True

        request = QNetworkRequest(
            QUrl(f"{BASE_URL}/hud/state")
        )

        request.setTransferTimeout(2000)

        self.network.get(request)

    def handle_response(self, reply):

        self.request_pending = False

        try:

            if reply.error() != (
                QNetworkReply.NetworkError.NoError
            ):

                self.message = (
                    "Backend disconnected."
                )

                self.set_status("OFFLINE")

                return

            data = json.loads(
                bytes(
                    reply.readAll()
                ).decode("utf-8")
            )

            self.message = data.get(
                "message", ""
            )

            messages = data.get(
                "conversations", []
            )

            for message in reversed(messages):

                if message.get("role") == "user":

                    self.user_text = message.get(
                        "text", ""
                    )

                    break

            for message in reversed(messages):

                if message.get("role") == "assistant":

                    self.assistant_text = message.get(
                        "text", ""
                    )

                    break

            self.set_status(
                data.get("status", "STANDBY")
            )

        except Exception as error:

            print(
                "Dynamic Island error:",
                error
            )

        finally:

            reply.deleteLater()

    # ==========================================
    # USER INTERACTION
    # ==========================================

    def mousePressEvent(self, event):

        if event.button() == (
            Qt.MouseButton.LeftButton
        ):

            self.manual_expanded = (
                not self.manual_expanded
            )

            if self.manual_expanded:

                self.resize_island(420, 180)

            else:

                width, height = SIZES.get(
                    self.status,
                    (190, 38)
                )

                self.resize_island(width, height)

        elif event.button() == (
            Qt.MouseButton.RightButton
        ):

            self.show_menu(
                event.globalPosition().toPoint()
            )

    def show_menu(self, position):

        menu = QMenu(self)

        menu.addAction(
            "Open Dashboard",
            lambda: subprocess.Popen(["wscript.exe", str(Path(__file__).resolve().parent.parent / "launch_jarvis.vbs")])
        )

        menu.addAction(
            "Hide Dynamic Island",
            self.toggle_visibility
        )

        menu.addSeparator()

        menu.addAction(
            "Exit Dynamic Island",
            QApplication.instance().quit
        )

        menu.exec(position)

    def toggle_visibility(self):

        self.enabled = not self.enabled

        if self.enabled:

            self.position_island()

            self.show()

        else:

            self.hide()


from PySide6.QtCore import QPointF
