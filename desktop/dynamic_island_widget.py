
from core import identity as brand
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from core.productivity.notification_client import NotificationClient
from desktop.productivity import open_productivity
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
    QWidget, QPushButton, QPlainTextEdit, QLabel,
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
    "SPEECH DETECTED": "#29f4b4",
    "INTERRUPTED": "#ffad69",
    "MICROPHONE UNAVAILABLE": "#ff707a",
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
    "SPEECH DETECTED": (400, 145),
    "INTERRUPTED": (320, 120),
    "MICROPHONE UNAVAILABLE": (390, 125),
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


class ReminderCard(QWidget):
    """Child of the existing Island. All HTTP calls run on one worker."""

    def __init__(self, island):
        super().__init__(island)
        self.island = island
        self.item = self.job = self.action = self.receipt = None
        self.client = NotificationClient("visual")
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="island")
        self.resize(460, 182)
        self.setStyleSheet("""
            QLabel {color:#56e6ff; font:bold 10pt Consolas}
            QPlainTextEdit {background:transparent;color:#d4e4eb;border:0;font:10pt "Segoe UI"}
            QPushButton {background:#0a2731;color:#56e6ff;border:1px solid #226477;
                         border-radius:12px;font:bold 10pt "Segoe UI"}
            QPushButton:hover {background:#104458}
            QPushButton:disabled {color:#64748b}
        """)
        self.header = QLabel(self)
        self.header.setGeometry(18, 0, 424, 28)
        self.title = QLabel(self)
        self.title.setTextFormat(Qt.TextFormat.PlainText)
        self.title.setStyleSheet('color:#edfaff;font:bold 12pt "Segoe UI"')
        self.title.setGeometry(18, 28, 424, 30)
        self.detail = QPlainTextEdit(self)
        self.detail.setReadOnly(True)
        self.detail.setGeometry(16, 59, 428, 68)
        self.ack = QPushButton("Acknowledge", self)
        self.snooze = QPushButton(self)
        self.ack.setGeometry(18, 135, 200, 32)
        self.snooze.setGeometry(242, 135, 200, 32)
        self.ack.clicked.connect(lambda: self.choose("acknowledge"))
        self.snooze.clicked.connect(lambda: self.choose("snooze"))
        self.hide()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sync)
        self.timer.start(100)
        QApplication.instance().aboutToQuit.connect(self.stop)

    def stop(self):
        self.timer.stop()
        self.worker.submit(self.client.close)
        self.worker.shutdown(wait=False)

    def display(self, item):
        previous = self.item
        self.item = item
        briefing = item and item.get("type") == "daily_briefing"
        self.ack.setText("Dismiss" if briefing else "Acknowledge")
        if item and item.get("type") == "proactive":
            self.header.setText("INTELLIGENCE")
            self.title.setText(item["title"])
            self.detail.setPlainText(item["message"])
            self.ack.setText("Dismiss")
            self.snooze.setText("Review")
            self.ack.setEnabled(True)
            self.snooze.setEnabled(True)
        elif briefing:
            if not previous or previous["notification_id"] != item["notification_id"]:
                self.expanded = False
            self.header.setText("DAILY BRIEFING")
            self.title.setText(item["title"])
            content = item["detail" if self.expanded else "message"]
            if self.detail.toPlainText() != content:
                self.detail.setPlainText(content)
            self.snooze.setText("Back" if self.expanded else "Open Briefing")
            self.ack.setEnabled(True)
            self.snooze.setEnabled(True)
        elif item:
            when = datetime.fromisoformat(item["scheduled_at"]).astimezone()
            self.header.setText(f"\u23f0  REMINDER   {item['priority'].upper()}   {when:%d %b  %I:%M %p}")
            self.title.setText(self.title.fontMetrics().elidedText(
                item["title"], Qt.TextElideMode.ElideRight, 420))
            if self.detail.toPlainText() != item["message"]:
                self.detail.setPlainText(item["message"])
            self.snooze.setText(f"Snooze  {item['snooze_minutes']} min")
            self.ack.setEnabled(True)
            self.snooze.setEnabled(item["snooze_available"])
        self.setVisible(bool(item))
        if bool(previous) != bool(item):
            self.island.fit_content()

    def choose(self, action):
        if action == "snooze" and self.item.get("type") == "proactive":
            self.worker.submit(open_productivity, "intelligence")
            return
        if action == "snooze" and self.item.get("type") == "daily_briefing":
            self.expanded = not self.expanded
            self.display(self.item)
            return
        if self.item.get("type") == "proactive":
            self.detail.setPlainText("Dismiss alert? Ctrl + Shift + Y to approve, Ctrl + Shift + N to reject.")
        self.ack.setEnabled(False)
        self.snooze.setEnabled(False)
        self.action = (self.item, action)

    def fetch(self):
        data = self.client.poll()
        if data is None:
            return None
        label = ""
        if not data["notification"]:
            try:
                progress = self.client.session.get("http://127.0.0.1:8765/api/engineering/progress",
                                                   timeout=.45, allow_redirects=False)
                if progress.ok:
                    label = progress.json()["label"]
            except Exception:
                pass
        item = data["notification"]
        vision_label = ""
        vision_detail = ""
        try:
            vision = self.client.session.get("http://127.0.0.1:8765/api/vision/status",
                                             timeout=.45, allow_redirects=False)
            if vision.ok and isinstance(vision.json(), dict):
                state = vision.json()["state"]
                if not isinstance(state, str):
                    state = ""
                marker = (state, vision.json().get("timestamp"))
                if marker != getattr(self, "_vision_state", None):
                    self._vision_state = marker
                    self._vision_until = time.monotonic()+5
                if state.isupper() and (vision.json()["busy"] or "APPROVAL" in state or
                                        time.monotonic()<self._vision_until):
                    vision_label = state
                    vision_detail = vision.json().get("detail","")[:160]
        except Exception:
            pass
        if item and item["visual_delivery_status"] == "claimed":
            return None
        if item and item["visual_delivery_status"] != "displayed":
            item = self.client.claim()
        return {"notification": item, "engineering": label, "vision": vision_label, "vision_detail":vision_detail}

    def sync(self):
        if self.job:
            kind, future = self.job
            if not future.done():
                return
            self.job = None
            result = future.result()
            if kind == "action":
                self.display(None if result else self.item)
                self.client.next_poll = 0
            elif kind == "fetch" and result and not self.action:
                self.island.engineering = result.get("engineering", "")
                label = result.get("vision", "")
                self.island.vision = label if isinstance(label, str) else ""
                detail = result.get("vision_detail","")
                if detail != getattr(self.island,"vision_detail",""):
                    self.island.vision_detail = detail
                    self.island.fit_content()
                self.display(result["notification"])
        if self.item and "token" in self.item and not self.isVisible():
            self.receipt = (self.item, False)
            self.display(None)
        if self.receipt:
            self.job = ("report", self.worker.submit(self.client.report, *self.receipt))
            self.receipt = None
        elif self.action:
            self.job = ("action", self.worker.submit(self.client.action, *self.action))
            self.action = None
        elif self.island.isVisible() and time.monotonic() >= self.client.next_poll:
            self.job = ("fetch", self.worker.submit(self.fetch))

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.item and "token" in self.item and self.island.height() >= self.y() + self.height():
            self.receipt = (self.item.copy(), True)
            self.item.pop("token")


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

        self.setWindowTitle(brand.ISLAND)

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
        self.card = ReminderCard(self)
        self.voice = {}
        self.stopping_token = None
        self.voice_pending = False
        self.voice_network = QNetworkAccessManager(self)
        self.voice_network.finished.connect(self.voice_response)
        self.stop_button = QPushButton("Stop speaking", self)
        self.stop_button.setGeometry(145, 5, 118, 28)
        self.stop_button.setStyleSheet("background:#183744;color:#90edff;border-radius:12px")
        self.stop_button.hide()
        self.stop_button.clicked.connect(self.stop_voice)
        self.voice_timer = QTimer(self)
        self.voice_timer.timeout.connect(self.fetch_voice)
        self.voice_timer.start(160)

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

        self.fit_content()

    def fit_content(self):
        width, height = (420, 180) if self.manual_expanded or getattr(self,"vision_detail","") else SIZES.get(self.status, (320, 110))
        if self.card.item:
            self.card.move(0, height)
            width = self.card.width()
            height += self.card.height()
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

        # Compact name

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
            brand.NAME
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
            getattr(self, "vision", "") or (
                (getattr(self, "engineering", "") or self.status)
                if self.status == "STANDBY" and not self.card.item else self.status)
        )

        # Expanded content

        self.conversation_height = (self.card.y() if self.card.item else height)
        if self.conversation_height > 80:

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

            if self.status in ("LISTENING", "SPEECH DETECTED"):
                samples = self.voice.get("waveform", [])
                index = i - bars + len(samples)
                amplitude = 1 + min(16, samples[index]*350) if index >= 0 else 1
            elif active:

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

        if self.voice:
            text = self.voice.get("message", "")
            if self.status == "SPEECH DETECTED":
                draft = self.voice.get("preview")
                text = "Preview - " + draft if draft else "Speech detected"
            elif self.status == "THINKING":
                text = "Heard - " + self.voice.get("final", "")
            elif self.status == "SPEAKING":
                text = self.voice.get("playback", "") + " | " + text
                if self.voice.get("final"):
                    text = "Heard - " + self.voice["final"][:70] + "\n" + text
        elif self.status == "SPEAKING":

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

        text = getattr(self,"vision_detail","") or text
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
                max(0, min(self.height(), self.conversation_height) - 90)
            ),
            Qt.AlignmentFlag.AlignHCenter
            | Qt.AlignmentFlag.AlignTop
            | Qt.TextFlag.TextWordWrap,
            text[:300]
        )

    # ==========================================
    # BACKEND SYNCHRONIZATION
    # ==========================================

    def voice_request(self, path):
        request = QNetworkRequest(QUrl(BASE_URL + "/api/voice/" + path))
        request.setTransferTimeout(1200)
        request.setAttribute(QNetworkRequest.Attribute.RedirectPolicyAttribute,
                             QNetworkRequest.RedirectPolicy.ManualRedirectPolicy)
        key = self.card.client.session.headers.get("X-Memory-Key", "")
        request.setRawHeader(b"X-Memory-Key", key.encode())
        return request

    def fetch_voice(self):
        if not self.voice_pending and "X-Memory-Key" in self.card.client.session.headers:
            self.voice_pending = True
            self.voice_network.get(self.voice_request("diagnostics"))

    def stop_voice(self):
        token = self.voice.get("play_id")
        if token and token != self.stopping_token:
            self.stopping_token = token
            self.stop_button.setEnabled(False)
            self.stop_button.setText("Stopping...")
            self.voice_network.post(self.voice_request("stop/" + token), b"")

    def voice_response(self, reply):
        reply.deleteLater()
        if not reply.url().path().endswith("/diagnostics"):
            if reply.error() != QNetworkReply.NetworkError.NoError:
                self.stopping_token = None
                self.stop_button.setEnabled(True)
                self.stop_button.setText("Stop speaking")
            return
        self.voice_pending = False
        self.voice = {}
        if reply.error() == QNetworkReply.NetworkError.NoError:
            try:
                self.voice = json.loads(bytes(reply.readAll()))
            except ValueError:
                pass
        token = self.voice.get("play_id")
        if token != self.stopping_token:
            self.stopping_token = None
            self.stop_button.setEnabled(True)
            self.stop_button.setText("Stop speaking")
        self.stop_button.setVisible(bool(token))
        if self.voice:
            self.set_status(self.voice["state"])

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
            if self.voice:
                return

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

            if self.card.item:
                self.fit_content()
                return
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
        from PySide6.QtWidgets import QMessageBox
        menu.addAction("About "+brand.NAME, lambda: QMessageBox.about(
            self,brand.DISPLAY,brand.FULL+"\n\n"+brand.MOTTO+"\n"+brand.TAGLINE))

        menu.addAction(
            "Open "+brand.TITLE,
            lambda: subprocess.Popen(["wscript.exe", str(Path(__file__).resolve().parent.parent / "launch_orion.vbs")])
        )

        menu.addAction(
            "Productivity", lambda: open_productivity()
        )
        import webbrowser
        menu.addAction("Open Engineering Dashboard", lambda: self.card.worker.submit(
            webbrowser.open, "http://127.0.0.1:8765/engineering"))
        menu.addAction("Open Vision Dashboard", lambda: self.card.worker.submit(
            webbrowser.open, "http://127.0.0.1:8765/vision"))
        for title, action in (("Refresh capture in 3 seconds","refresh"),
                              ("Cancel screen analysis","cancel"), ("Clear screen context","clear")):
            menu.addAction(title, lambda checked=False, op=action: self.card.worker.submit(
                self.card.client.session.post, "http://127.0.0.1:8765/api/vision/"+op,
                json={"delay":3 if op=="refresh" else 0}, timeout=2, allow_redirects=False))

        menu.addAction(
            "Hide "+brand.ISLAND,
            self.toggle_visibility
        )

        menu.addSeparator()

        menu.addAction(
            "Exit "+brand.ISLAND,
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
