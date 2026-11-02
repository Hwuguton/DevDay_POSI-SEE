"""Scrollable end-of-session report, rendered with native Qt widgets."""
from datetime import datetime

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from .report import format_duration

BLUE = "#3274ff"
INK = "#202e4d"
MUTED = "#7183a1"


def label(text, size=12, color=INK, bold=False):
    w = QLabel(text)
    w.setWordWrap(True)
    w.setFont(QFont("Malgun Gothic", size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
    w.setStyleSheet(f"color:{color}; background:transparent;")
    return w


def card():
    w = QFrame()
    w.setObjectName("card")
    w.setStyleSheet("QFrame#card {background:white; border-radius:24px;}")
    layout = QVBoxLayout(w)
    layout.setContentsMargins(26, 24, 26, 24)
    layout.setSpacing(14)
    return w, layout


class RatioRing(QWidget):
    def __init__(self, value):
        super().__init__()
        self.value = value
        self.setFixedSize(230, 230)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(14, 14, 202, 202)
        p.setPen(QPen(QColor("#e9eef8"), 17))
        p.drawEllipse(rect)
        p.setPen(QPen(QColor(BLUE), 17, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if self.value:
            p.drawArc(rect, 90 * 16, -round(self.value * 3.6 * 16))
        p.setPen(QColor(INK))
        p.setFont(QFont("Malgun Gothic", 39, QFont.Weight.Bold))
        p.drawText(QRectF(0, 65, 230, 80), Qt.AlignmentFlag.AlignCenter,
                   f"{self.value}%" if self.value is not None else "—")
        p.setFont(QFont("Malgun Gothic", 12))
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(0, 145, 230, 35), Qt.AlignmentFlag.AlignCenter, "유지율")


class ScoreChart(QWidget):
    def __init__(self, summary):
        super().__init__()
        self.summary = summary
        self.setMinimumHeight(260)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(QFont("Malgun Gothic", 10))
        plot = QRectF(40, 16, max(1, self.width() - 55), self.height() - 55)
        for value in (0, 25, 50, 75, 100):
            y = plot.bottom() - plot.height() * value / 100
            p.setPen(QPen(QColor("#dce6fa"), 1, Qt.PenStyle.DashLine))
            p.drawLine(plot.left(), y, plot.right(), y)
            p.setPen(QColor(MUTED))
            p.drawText(QRectF(0, y - 10, 32, 22), Qt.AlignmentFlag.AlignRight, str(value))
        duration = max(30, self.summary["session_sec"])
        points = self.summary.get("timeline", [])
        # Separate paths prevent lines across unmeasured 30-second bins.
        groups = []
        for item in points:
            if not groups or item["start_sec"] != groups[-1][-1]["start_sec"] + 30:
                groups.append([])
            groups[-1].append(item)
        for group in groups:
            path = QPainterPath()
            coords = [(plot.left() + item["start_sec"] / duration * plot.width(),
                       plot.bottom() - item["score"] / 100 * plot.height()) for item in group]
            path.moveTo(*coords[0])
            for xy in coords[1:]:
                path.lineTo(*xy)
            area = QPainterPath(path)
            area.lineTo(coords[-1][0], plot.bottom())
            area.lineTo(coords[0][0], plot.bottom())
            area.closeSubpath()
            p.fillPath(area, QColor("#e8f0ff"))
            p.setPen(QPen(QColor(BLUE), 4))
            p.drawPath(path)
            p.setBrush(QColor("white"))
            for x, y in coords:
                p.drawEllipse(QRectF(x - 5, y - 5, 10, 10))
        p.setPen(QColor(MUTED))
        p.drawText(QRectF(40, plot.bottom() + 12, 100, 25), "시작")
        p.drawText(QRectF(40, plot.bottom() + 12, plot.width(), 25), Qt.AlignmentFlag.AlignRight,
                   f"종료 · {format_duration(self.summary['session_sec'])}")
        if not points:
            p.drawText(plot, Qt.AlignmentFlag.AlignCenter, "측정된 점수가 없습니다.")


class ReportDialog(QDialog):
    def __init__(self, summary, parent=None, saved_path=None):
        super().__init__(parent)
        self.setWindowTitle("POSI-SEE · 오늘의 자세 분석 결과")
        self.resize(960, 860)
        if self.screen():
            self.resize(min(960, self.screen().availableGeometry().width() - 60),
                        min(860, self.screen().availableGeometry().height() - 60))
        self.setStyleSheet("QDialog, QScrollArea, QWidget#report {background:#f4f6fb;} QScrollArea {border:0;}")
        outer = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        page.setObjectName("report")
        body = QVBoxLayout(page)
        body.setContentsMargins(28, 26, 28, 26)
        body.setSpacing(20)
        heading = QHBoxLayout()
        heading.addWidget(label("POSI-SEE", 25, bold=True))
        heading.addStretch()
        heading.addWidget(label("SESSION SUMMARY", 11, MUTED))
        body.addLayout(heading)
        body.addWidget(label(datetime.now().strftime("POSTURE HEALTH REPORT  ·  %Y.%m.%d  %H:%M"), 11, MUTED))
        body.addWidget(label("오늘의 자세 분석 결과", 28, bold=True))
        body.addWidget(label("측정이 완료되었습니다. 오늘의 자세 습관을 확인해 보세요.", 12, MUTED))
        panel, layout = card()
        layout.addWidget(label("종합 자세 평가", 20, bold=True))
        row = QHBoxLayout()
        row.addWidget(RatioRing(summary["good_pct"]))
        details = QVBoxLayout()
        pct = f"{summary['good_pct']}%" if summary["good_pct"] is not None else "—"
        details.addWidget(label(f"바른 자세 {pct}", 25, BLUE, True))
        details.addWidget(label("측정 시간 중 바른 자세를 유지한 비율입니다.", 12, MUTED))
        score = summary['avg_score']
        details.addWidget(label(f"평균 자세 점수 {str(score) + '점' if score is not None else '—'}", 16, BLUE, True))
        row.addLayout(details, 1)
        layout.addLayout(row)
        body.addWidget(panel)
        grid = QGridLayout()
        recovery = summary.get("avg_recovery_sec")
        metrics = [("자세 경고", f"{summary['warnings']}회", "화면 제어가 시작된 횟수"),
                   ("평균 복귀 시간", format_duration(recovery) if recovery is not None else "—",
                    "경고 후 바른 자세로 돌아온 시간" if recovery is not None else "기록된 자세 복귀가 없습니다"),
                   ("측정 시간", format_duration(summary['measured_sec']), f"전체 세션 {format_duration(summary['session_sec'])}"),
                   ("자리 비움", format_duration(summary['away_sec']), "자세 측정 시간에서 제외")]
        for i, (title, value, caption) in enumerate(metrics):
            panel, layout = card()
            layout.addWidget(label(title, 12, MUTED))
            layout.addWidget(label(value, 26, bold=True))
            layout.addWidget(label(caption, 11, MUTED))
            grid.addWidget(panel, i // 2, i % 2)
        body.addLayout(grid)
        panel, layout = card()
        layout.addWidget(label("시간별 자세 점수", 20, bold=True))
        layout.addWidget(label("실제 측정 점수의 30초 구간 평균입니다. 미측정 구간은 연결하지 않습니다.", 11, MUTED))
        layout.addWidget(ScoreChart(summary))
        body.addWidget(panel)
        panel, layout = card()
        layout.addWidget(label("잘못된 자세 원인 분석", 20, bold=True))
        layout.addWidget(label("바르지 않은 자세 시간 중 더 크게 벗어난 항목의 비율", 11, MUTED))
        causes = sorted(((k, v) for k, v in summary['causes_pct'].items() if v), key=lambda x: -x[1])
        for index, (name, value) in enumerate(causes):
            layout.addWidget(label(f"{name}    {value}%", 12, MUTED))
            bar = QFrame()
            bar.setFixedHeight(18)
            bar.setStyleSheet("background:#ecf0f8; border-radius:6px;")
            bars = QHBoxLayout(bar)
            bars.setContentsMargins(0, 0, 0, 0)
            fill = QFrame()
            fill.setStyleSheet(f"background:{BLUE if index == 0 else '#8bb5ff'}; border-radius:6px;")
            bars.addWidget(fill, max(1, value))
            if value < 100:
                bars.addStretch(100 - value)
            layout.addWidget(bar)
        if not causes:
            layout.addWidget(label("기록된 나쁜 자세가 없습니다.", 12, MUTED))
        upright = summary['avg_upright_sec']
        layout.addWidget(label("경고 전 평균 유지 시간: " + (format_duration(upright) if upright is not None else "경고 없음"), 11, MUTED))
        body.addWidget(panel)
        panel, layout = card()
        panel.setStyleSheet("QFrame#card {background:#e5eeff; border-radius:24px;}")
        layout.addWidget(label("맞춤 자세 개선 가이드", 16, BLUE, True))
        tips = {"구부정함": "모니터 상단을 눈높이에 맞추고, 목과 등을 편안하게 세워 보세요.",
                "머리가 앞으로 나옴": "모니터와 거리를 두고, 머리가 어깨 위에 오도록 자세를 조정해 보세요.",
                "한쪽으로 기울어짐": "양쪽 어깨의 높이를 맞추고, 체중을 고르게 나누어 앉아 보세요.",
                "턱 괴기": "턱을 받친 손을 내려놓고, 팔을 편안하게 책상 위에 두세요."}
        layout.addWidget(label((f"{causes[0][0]}이 가장 많이 감지되었습니다. " + tips.get(causes[0][0], "주기적으로 자세를 점검해 보세요."))
                               if causes else "바른 자세를 꾸준히 유지하고, 주기적으로 자리에서 일어나 움직여 보세요.", 12))
        body.addWidget(panel)
        body.addWidget(label(f"리포트를 이 PC에 저장했습니다.\n{saved_path}" if saved_path else "리포트를 저장하지 못했습니다. 현재 창에서 결과를 확인해 주세요.", 10, MUTED))
        scroll.setWidget(page)
        outer.addWidget(scroll)
        close = QPushButton("확인 · 종료")
        close.setMinimumHeight(40)
        close.setStyleSheet(f"background:{BLUE}; color:white; border:0; border-radius:10px; font-size:14px;")
        close.clicked.connect(self.accept)
        outer.addWidget(close)
