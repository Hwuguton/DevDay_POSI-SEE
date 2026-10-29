"""작업 창 위의 경고 오버레이.

강제 스크롤 모드: 포커스를 가져가지 않고 클릭을 통과시킨다.
화면 잠금 모드: 모든 모니터를 덮고 입력을 직접 받아 버린다. 저수준 훅을 거치지 않는
정밀 터치패드 스크롤·제스처도 아래 창에 닿지 않는다.
"""
from PySide6.QtCore import QEvent, Qt, QRectF
from PySide6.QtGui import QColor, QCursor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import config


class WarningOverlay(QWidget):
    def __init__(self):
        self.locking = config.INTERVENTION == "lock"
        flags = (Qt.WindowType.Tool
                 | Qt.WindowType.FramelessWindowHint
                 | Qt.WindowType.WindowStaysOnTopHint
                 | Qt.WindowType.WindowDoesNotAcceptFocus)
        if not self.locking:
            flags |= Qt.WindowType.WindowTransparentForInput
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def show_warning(self):
        if self.locking:
            self.setGeometry(QGuiApplication.primaryScreen().virtualGeometry())
        else:
            screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
            self.setGeometry(screen.geometry())
        self.show()
        self.raise_()

    # 잠금 중 오버레이에 닿은 입력은 아무 데도 전달하지 않는다.
    def _swallow(self, e):
        e.accept()

    mousePressEvent = mouseReleaseEvent = mouseDoubleClickEvent = mouseMoveEvent = _swallow
    wheelEvent = keyPressEvent = keyReleaseEvent = _swallow

    def event(self, e):
        if self.locking and e.type() in (QEvent.Type.Gesture, QEvent.Type.NativeGesture,
                                         QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate,
                                         QEvent.Type.TouchEnd):
            e.accept()
            return True
        return super().event(e)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        origin = self.geometry().topLeft()
        screens = QGuiApplication.screens() if self.locking else [None]
        for screen in screens:
            rect = screen.geometry().translated(-origin) if screen else self.rect()
            self._paint_screen(p, QRectF(rect))

    def _paint_screen(self, p: QPainter, area: QRectF):
        red = QColor(229, 57, 53)

        if self.locking:
            # 잠긴 화면임을 보여 주는 어둡게 처리. 투명(알파 0)이면 입력이 통과하므로 반드시 채운다.
            p.fillRect(area, QColor(0, 0, 0, 90))

        # 화면 테두리
        pen = QPen(red, 10)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(area.adjusted(5, 5, -5, -5))

        # 상단 중앙 배너
        w, h = 720, 120
        banner = QRectF(area.left() + (area.width() - w) / 2, area.top() + 48, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(229, 57, 53, 230))
        p.drawRoundedRect(banner, 18, 18)

        p.setPen(Qt.GlobalColor.white)
        title = QFont("Malgun Gothic", 26, QFont.Weight.Bold)
        p.setFont(title)
        p.drawText(banner.adjusted(0, 14, 0, -44), Qt.AlignmentFlag.AlignCenter, "자세를 바로 해주세요")
        p.setFont(QFont("Malgun Gothic", 12))
        sub = ("화면이 잠겼습니다. 바른 자세로 돌아오면 풀립니다 · Esc 긴급 정지" if self.locking
               else "바른 자세로 돌아오면 자동으로 멈춥니다 · Esc 긴급 정지")
        p.drawText(banner.adjusted(0, 70, 0, -12), Qt.AlignmentFlag.AlignCenter, sub)
