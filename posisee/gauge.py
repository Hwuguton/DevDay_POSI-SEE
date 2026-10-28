"""자세 게이지 바(정상/주의/경고 구간 + 현재 위치 ▲ + 점수)와 상시 표시용 떠 있는 창."""
from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QVBoxLayout, QWidget

from . import config
from .report import score, zone

COLORS = {"good": "#2e7d32", "warn": "#f9a825", "bad": "#e53935", "idle": "#757575"}
ZONE_TEXT = {"good": "정상", "warn": "주의", "bad": "나쁜 자세"}


class PostureGauge(QWidget):
    def __init__(self, parent=None, dark=False):
        super().__init__(parent)
        self.dark = dark
        self._worst: float | None = None   # 심각도. None = 판정 없음(회색 게이지 + 상태 문장)
        self._text = ""
        self._note = ""                    # 오른쪽에 붙는 보조 경고 (고개 숙임)
        self.setMinimumSize(220, 50)

    def set_value(self, worst: float, note: str = ""):
        self._worst = max(0.0, worst)
        self._text = f"{ZONE_TEXT[zone(self._worst)]} · {score(self._worst)}점"
        self._note = note
        self.update()

    def set_idle(self, text: str):
        self._worst = None
        self._text = text
        self._note = ""
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w = self.width()
        idle = self._worst is None
        fg = QColor("white") if self.dark else QColor("#222")

        p.setPen(fg)
        p.setFont(QFont("Malgun Gothic", 10, QFont.Weight.Bold))
        p.drawText(QRectF(0, 0, w, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, self._text)
        if self._note:
            p.setPen(QColor(COLORS["warn"]))
            p.drawText(QRectF(0, 0, w, 20), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, self._note)

        # 구간 경계: 진입 기준의 절반 / 진입 기준 (report.zone과 같다)
        bar = QRectF(0, 24, w, 14)
        edges = [0.0, 0.5 / config.GAUGE_MAX_SEVERITY, 1.0 / config.GAUGE_MAX_SEVERITY, 1.0]
        p.setFont(QFont("Malgun Gothic", 7))
        for a, b, key in zip(edges, edges[1:], ("good", "warn", "bad")):
            seg = QRectF(a * w, bar.top(), (b - a) * w, bar.height())
            color = QColor(COLORS["idle"] if idle else COLORS[key])
            if idle:
                color.setAlpha(120)
            p.fillRect(seg.adjusted(0.5, 0, -0.5, 0), color)
            p.setPen(Qt.GlobalColor.white)
            p.drawText(seg, Qt.AlignmentFlag.AlignCenter, ZONE_TEXT[key])

        if not idle:
            x = min(max(min(self._worst / config.GAUGE_MAX_SEVERITY, 1.0) * w, 5), w - 5)
            p.setPen(QPen(fg, 2))
            p.drawLine(QPointF(x, bar.top() - 2), QPointF(x, bar.bottom()))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fg)
            p.drawPolygon(QPolygonF([QPointF(x, bar.bottom() + 1), QPointF(x - 5, bar.bottom() + 9),
                                     QPointF(x + 5, bar.bottom() + 9)]))


class FloatingGauge(QWidget):
    """다른 창을 띄워도 보이는 게이지. 포커스를 가져가지 않고, 끌어서 옮길 수 있다.

    처음엔 화면 좌측 상단에 뜨고, 옮긴 위치는 저장해 두었다가 다음 실행 때 그 자리에 띄운다.
    """

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool
                         | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip("끌어서 옮기기")
        self.gauge = PostureGauge(self, dark=True)
        self.gauge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 6)
        layout.addWidget(self.gauge)
        self.resize(260, 66)
        self._drag_offset: QPoint | None = None

    def show_at_saved(self):
        pos = config.load_gauge_pos()
        if pos is None or not self._on_screen(QPoint(*pos)):
            area = QGuiApplication.primaryScreen().availableGeometry()
            pos = (area.left() + 16, area.top() + 16)
        self.move(*pos)
        self.show()
        self.raise_()

    def _on_screen(self, pos: QPoint) -> bool:
        """저장된 위치가 지금 연결된 화면 안에 있는지 (모니터 분리 대비)."""
        rect = QRect(pos, self.size())
        return any(s.availableGeometry().intersects(rect) for s in QGuiApplication.screens())

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = e.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, e):
        if self._drag_offset is not None:
            self.move(e.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, e):
        if self._drag_offset is not None and e.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            try:
                config.save_gauge_pos(self.x(), self.y())
            except OSError:
                pass

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 20, 20, 200))
        p.drawRoundedRect(QRectF(self.rect()), 10, 10)
