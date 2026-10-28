"""작업 창 위의 경고 오버레이. 포커스를 가져가지 않고 클릭을 통과시킨다."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QCursor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import config


class WarningOverlay(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def show_warning(self):
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        self.setGeometry(screen.geometry())
        self.show()
        self.raise_()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        red = QColor(229, 57, 53)
        locking = config.INTERVENTION == "lock"

        if locking:
            p.fillRect(self.rect(), QColor(0, 0, 0, 90))  # 잠긴 화면임을 보여 주는 어둡게 처리

        # 화면 테두리
        pen = QPen(red, 10)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(self.rect().adjusted(5, 5, -5, -5))

        # 상단 중앙 배너
        w, h = 720, 120
        banner = QRectF((self.width() - w) / 2, 48, w, h)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(229, 57, 53, 230))
        p.drawRoundedRect(banner, 18, 18)

        p.setPen(Qt.GlobalColor.white)
        title = QFont("Noto Sans CJK KR", 26, QFont.Weight.Bold)
        p.setFont(title)
        p.drawText(banner.adjusted(0, 14, 0, -44), Qt.AlignmentFlag.AlignCenter, "자세를 바로 해주세요")
        p.setFont(QFont("Noto Sans CJK KR", 12))
        sub = ("화면이 잠겼습니다. 바른 자세로 돌아오면 풀립니다 · Esc 긴급 정지" if locking
               else "바른 자세로 돌아오면 자동으로 멈춥니다 · Esc 긴급 정지")
        p.drawText(banner.adjusted(0, 70, 0, -12), Qt.AlignmentFlag.AlignCenter, sub)
