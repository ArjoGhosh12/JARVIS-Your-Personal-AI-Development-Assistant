
from core import identity as brand
import json
import math
import webbrowser

from PySide6.QtCore import (
    Qt,
    QTimer,
    QPoint,
    QRectF,
    QUrl,
    Signal
)

from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QFont,
    QRadialGradient
)

from PySide6.QtWidgets import (
    QWidget,
    QApplication,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QHBoxLayout,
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


# ==========================================
# ANIMATED ARC REACTOR
# ==========================================

class ArcReactor(QWidget):

    clicked = Signal()
    double_clicked = Signal()

    def __init__(self):

        super().__init__()

        self.setFixedSize(160, 160)

        self.status = "STANDBY"

        self.angle = 0
        self.phase = 0

        self.drag_offset = None
        self.press_position = None
        self.dragged = False

        self.click_timer = QTimer(self)
        self.click_timer.setSingleShot(True)
        self.click_timer.timeout.connect(
            self.clicked.emit
        )

        self.timer = QTimer(self)

        self.timer.timeout.connect(
            self.animate
        )

        # Approximately 30 FPS
        self.timer.start(33)

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

    def set_status(self, status):

        self.status = status

        self.update()

    def animate(self):

        speed = {
            "STANDBY": 0.5,
            "LISTENING": 2,
            "THINKING": 3,
            "SPEAKING": 1.5,
            "EXECUTING": 2.5,
            "OFFLINE": 0
        }.get(self.status, 1)

        self.angle = (
            self.angle + speed
        ) % 360

        self.phase += 0.08

        self.update()

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.translate(80, 80)

        color = QColor(
            COLORS.get(
                self.status,
                "#56e6ff"
            )
        )

        # Outer glow

        gradient = QRadialGradient(
            0, 0, 78
        )

        glow = QColor(color)
        glow.setAlpha(75)

        transparent = QColor(color)
        transparent.setAlpha(0)

        gradient.setColorAt(0, glow)
        gradient.setColorAt(1, transparent)

        painter.setPen(
            Qt.PenStyle.NoPen
        )

        painter.setBrush(gradient)

        painter.drawEllipse(
            QRectF(-78, -78, 156, 156)
        )

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )

        # Outer circular ring

        painter.setPen(
            QPen(color, 1)
        )

        painter.drawEllipse(
            QRectF(-69, -69, 138, 138)
        )

        # Outer tick marks

        painter.save()

        painter.rotate(self.angle * 0.3)

        for i in range(60):

            painter.save()

            painter.rotate(i * 6)

            length = 8 if i % 5 == 0 else 3

            painter.drawLine(
                0, -65,
                0, -65 + length
            )

            painter.restore()

        painter.restore()

        # Rotating outer arcs

        painter.save()

        painter.rotate(self.angle)

        painter.setPen(
            QPen(color, 3)
        )

        for start in (0, 120, 240):

            painter.drawArc(
                QRectF(-54, -54, 108, 108),
                start * 16,
                85 * 16
            )

        painter.restore()

        # Counter-rotating inner arcs

        painter.save()

        painter.rotate(
            -self.angle * 1.5
        )

        painter.setPen(
            QPen(color, 5)
        )

        for start in range(0, 360, 60):

            painter.drawArc(
                QRectF(-43, -43, 86, 86),
                start * 16,
                35 * 16
            )

        painter.restore()

        # Audio-state pulse

        pulse = 29

        if self.status in (
            "LISTENING",
            "SPEAKING"
        ):

            pulse += (
                math.sin(self.phase) * 4
            )

        painter.setPen(
            QPen(color, 2)
        )

        painter.setBrush(
            QColor(3, 17, 26, 230)
        )

        painter.drawEllipse(
            QRectF(
                -pulse,
                -pulse,
                pulse * 2,
                pulse * 2
            )
        )

        # Central label

        painter.setPen(color)

        painter.setFont(
            QFont("Consolas", 10, QFont.Weight.Bold)
        )

        painter.drawText(
            QRectF(-40, -15, 80, 30),
            Qt.AlignmentFlag.AlignCenter,
            brand.NAME
        )

        painter.end()

    # ======================================
    # DRAG AND CLICK CONTROLS
    # ======================================

    def mousePressEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:

            self.press_position = (
                event.globalPosition().toPoint()
            )

            self.drag_offset = (
                self.press_position
                - self.window().pos()
            )

            self.dragged = False

    def mouseMoveEvent(self, event):

        if self.drag_offset is None:
            return

        position = (
            event.globalPosition().toPoint()
        )

        distance = (
            position - self.press_position
        ).manhattanLength()

        if distance > 5:

            self.dragged = True

        if self.dragged:

            self.window().move(
                position - self.drag_offset
            )

    def mouseReleaseEvent(self, event):

        if event.button() == Qt.MouseButton.LeftButton:

            if not self.dragged:

                self.click_timer.start(
                    QApplication.doubleClickInterval()
                )

            self.drag_offset = None

    def mouseDoubleClickEvent(self, event):

        self.click_timer.stop()

        self.dragged = True

        self.double_clicked.emit()


# ==========================================
# FLOATING ORION WINDOW
# ==========================================

class FloatingOrion(QWidget):

    toggle_requested = Signal()

    def __init__(self):

        super().__init__()

        self.expanded = False
        self.request_pending = False

        self.setWindowTitle(
            brand.NAME+" Floating Assistant"
        )

        self.setWindowFlags(

            Qt.WindowType.FramelessWindowHint

            | Qt.WindowType.WindowStaysOnTopHint

            | Qt.WindowType.Tool

        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setStyleSheet("""
            QLabel {
                color: #9beaff;
                font-family: Consolas;
            }

            QPushButton {
                background: #092532;
                color: #80e7ff;
                border: 1px solid #245568;
                border-radius: 5px;
                padding: 8px;
                font-family: Consolas;
            }

            QPushButton:hover {
                background: #174557;
            }
        """)

        self.layout = QVBoxLayout(self)

        self.layout.setContentsMargins(
            5, 5, 5, 5
        )

        self.layout.setSpacing(4)

        self.create_panel()

        self.reactor = ArcReactor()

        self.layout.addWidget(
            self.reactor,
            alignment=Qt.AlignmentFlag.AlignRight
        )

        self.status_label = QLabel(
            "STANDBY"
        )

        self.status_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.status_label.setStyleSheet("""
            background: rgba(3, 17, 26, 210);
            border-radius: 5px;
            padding: 4px;
            font-size: 10px;
            letter-spacing: 2px;
        """)

        self.layout.addWidget(
            self.status_label,
            alignment=Qt.AlignmentFlag.AlignRight
        )

        self.reactor.clicked.connect(
            self.toggle_panel
        )

        self.reactor.double_clicked.connect(
            self.open_dashboard
        )

        self.toggle_requested.connect(
            self.toggle_visibility
        )

        self.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )

        self.customContextMenuRequested.connect(
            self.show_menu
        )

        # Asynchronous backend communication

        self.network = QNetworkAccessManager(self)

        self.network.finished.connect(
            self.handle_response
        )

        self.poll_timer = QTimer(self)

        self.poll_timer.timeout.connect(
            self.fetch_state
        )

        self.poll_timer.start(750)

        self.adjustSize()

        self.position_widget()

        self.fetch_state()

    def create_panel(self):

        self.panel = QWidget()

        self.panel.setFixedWidth(300)

        self.panel.setObjectName(
            "conversationPanel"
        )

        self.panel.setStyleSheet("""
            QWidget#conversationPanel {
                background: rgba(3, 17, 26, 240);
                border: 1px solid #286276;
                border-radius: 12px;
            }
        """)

        panel_layout = QVBoxLayout(
            self.panel
        )

        panel_layout.setContentsMargins(
            16, 16, 16, 16
        )

        title = QLabel(
            brand.DISPLAY
        )

        title.setStyleSheet("""
            font-size: 13px;
            font-weight: bold;
            color: #56e6ff;
        """)

        panel_layout.addWidget(title)

        self.message_label = QLabel(
            "Awaiting your instructions, sir."
        )

        self.message_label.setWordWrap(True)

        self.message_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.message_label.setStyleSheet("""
            color: #d0edf5;
            font-size: 12px;
            padding: 10px 0;
        """)

        panel_layout.addWidget(
            self.message_label
        )

        self.user_label = QLabel(
            "YOU: --"
        )

        self.user_label.setWordWrap(True)

        self.user_label.setTextFormat(
            Qt.TextFormat.PlainText
        )

        self.user_label.setStyleSheet("""
            color: #a78bfa;
            font-size: 11px;
        """)

        panel_layout.addWidget(
            self.user_label
        )

        self.telemetry_label = QLabel(
            "CPU --%  |  RAM --%"
        )

        self.telemetry_label.setStyleSheet("""
            font-size: 10px;
            color: #7faebd;
            padding: 8px 0;
        """)

        panel_layout.addWidget(
            self.telemetry_label
        )

        buttons = QHBoxLayout()

        dashboard = QPushButton(
            "DASHBOARD"
        )

        dashboard.clicked.connect(
            self.open_dashboard
        )

        collapse = QPushButton(
            "COLLAPSE"
        )

        collapse.clicked.connect(
            self.toggle_panel
        )

        buttons.addWidget(dashboard)
        buttons.addWidget(collapse)

        panel_layout.addLayout(buttons)

        self.layout.addWidget(
            self.panel
        )

        self.panel.hide()

    # ======================================
    # WINDOW MANAGEMENT
    # ======================================

    def position_widget(self):

        screen = QApplication.primaryScreen()

        geometry = screen.availableGeometry()

        self.move(

            geometry.right()
            - self.width()
            - 20,

            geometry.bottom()
            - self.height()
            - 20

        )

    def toggle_panel(self):

        old_bottom_right = (
            self.geometry().bottomRight()
        )

        self.expanded = not self.expanded

        self.panel.setVisible(
            self.expanded
        )

        self.layout.activate()

        self.adjustSize()

        self.move(

            old_bottom_right.x()
            - self.width() + 1,

            old_bottom_right.y()
            - self.height() + 1

        )

        self.clamp_to_screen()

    def clamp_to_screen(self):

        screen = QApplication.screenAt(
            self.geometry().center()
        )

        if screen is None:

            screen = QApplication.primaryScreen()

        area = screen.availableGeometry()

        x = max(
            area.left(),
            min(
                self.x(),
                area.right() - self.width() + 1
            )
        )

        y = max(
            area.top(),
            min(
                self.y(),
                area.bottom() - self.height() + 1
            )
        )

        self.move(x, y)

    def toggle_visibility(self):

        if self.isVisible():

            self.hide()

        else:

            self.show()

            self.raise_()

            self.clamp_to_screen()

    def open_dashboard(self):

        webbrowser.open(BASE_URL)

    def show_menu(self, position):

        menu = QMenu(self)

        menu.addAction(
            "Expand / Collapse",
            self.toggle_panel
        )

        menu.addAction(
            "Open Dashboard",
            self.open_dashboard
        )

        menu.addAction(
            "Hide Assistant",
            self.hide
        )

        menu.addSeparator()

        menu.addAction(
            "Exit Floating Assistant",
            QApplication.instance().quit
        )

        menu.exec(
            self.mapToGlobal(position)
        )

    # ======================================
    # BACKEND SYNCHRONIZATION
    # ======================================

    def fetch_state(self):

        if self.request_pending:
            return

        self.request_pending = True

        request = QNetworkRequest(
            QUrl(f"{BASE_URL}/hud/state")
        )

        request.setTransferTimeout(2000)

        self.network.get(request)


    def follow_active_window(self):

        if not self.enabled:
            self.hide()
            return

        screen = QApplication.primaryScreen()

        geometry = screen.availableGeometry()

        x = (
            geometry.x()
            + (geometry.width() - self.width()) // 2
        )

        y = geometry.y() + 5

        self.move(x, y)

        if not self.isVisible():
            self.show()

            
    def handle_response(self, reply):

        self.request_pending = False

        try:

            if reply.error() != (
                QNetworkReply.NetworkError.NoError
            ):

                self.reactor.set_status(
                    "OFFLINE"
                )

                self.status_label.setText(
                    "OFFLINE"
                )

                self.message_label.setText(
                    "Backend disconnected."
                )

                return

            raw = bytes(
                reply.readAll()
            ).decode("utf-8")

            data = json.loads(raw)

            status = data.get(
                "status", "STANDBY"
            )

            self.reactor.set_status(status)

            self.status_label.setText(status)

            self.message_label.setText(
                data.get("message", "")[:500]
            )

            telemetry = data.get(
                "telemetry", {}
            )

            cpu = telemetry.get("cpu", "--")
            ram = telemetry.get("ram", "--")

            self.telemetry_label.setText(
                f"CPU {cpu}%  |  RAM {ram}%"
            )

            messages = data.get(
                "conversations", []
            )

            for message in reversed(messages):

                if message["role"] == "user":

                    text = message["text"][:250]

                    self.user_label.setText(
                        f"YOU: {text}"
                    )

                    break

        except Exception as error:

            print(
                f"HUD update error: {error}"
            )

        finally:

            reply.deleteLater()
