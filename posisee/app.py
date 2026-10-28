"""메인 창과 감시 흐름(입력 → 판정 → 지속 시간 → 개입 → 회복)."""
import sys
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QVBoxLayout, QWidget)

from . import config, winctl
from .camera import CameraWorker
from .config import Baseline
from .gauge import COLORS, FloatingGauge, PostureGauge
from .overlay import WarningOverlay
from .posture import Monitor, Phase, Reading, Smoother, classify, deviations
from .report import Sample, SessionStats, format_duration, format_report


def badge(label: QLabel, text: str, color: str):
    label.setText(text)
    label.setStyleSheet(f"background:{color}; color:white; border-radius:8px; padding:6px 12px;")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("POSI-SEE")

        self.baseline: Baseline | None = config.load_baseline()
        self.smoother = Smoother()
        self.monitor = Monitor()
        self.overlay = WarningOverlay()
        self.paused = False
        self.calibrating_until: float | None = None
        self.calib_samples = []
        self.target = None
        self.input_lock = winctl.InputLock()
        self.active = False   # 개입(경고 + 화면 제어) 실행 중
        self.last_frame = time.monotonic()
        self.camera_error: str | None = None
        self.missing_since: float | None = None   # 사람이 안 보이기 시작한 시각
        self.stats = SessionStats(time.monotonic())
        self.floating = FloatingGauge()

        self._build_ui()
        if config.FLOATING_GAUGE:
            self.floating.show_at_saved()

        self.scroll_timer = QTimer(self, interval=config.SCROLL_INTERVAL_MS)
        self.scroll_timer.timeout.connect(self._do_scroll)

        winctl.esc_pressed()  # 시작 전 눌린 기록 비우기
        self.esc_timer = QTimer(self, interval=30)
        self.esc_timer.timeout.connect(self._check_esc)
        self.esc_timer.start()

        self.watchdog = QTimer(self, interval=200)
        self.watchdog.timeout.connect(self._check_frames)
        self.watchdog.start()

        self.worker = CameraWorker()
        self.worker.frame_ready.connect(self._on_frame)
        self.worker.metrics_ready.connect(self._on_metrics)
        self.worker.error.connect(self._on_camera_error)
        self.worker.start()

        self._refresh(None)

    # ---------- UI ----------
    def _build_ui(self):
        self.preview = QLabel("웹캠 연결 중…", alignment=Qt.AlignmentFlag.AlignCenter)
        self.preview.setFixedSize(480, 360)
        self.preview.setStyleSheet("background:#111; color:#aaa; border-radius:10px;")

        self.posture_label = QLabel()
        self.scroll_label = QLabel()
        for lbl in (self.posture_label, self.scroll_label):
            lbl.setFont(QFont("Malgun Gothic", 11, QFont.Weight.Bold))

        status_row = QHBoxLayout()
        status_row.addWidget(QLabel("자세 상태"))
        status_row.addWidget(self.posture_label)
        status_row.addSpacing(16)
        status_row.addWidget(QLabel("화면 잠금" if config.INTERVENTION == "lock" else "강제 스크롤"))
        status_row.addWidget(self.scroll_label)
        status_row.addStretch()

        self.gauge = PostureGauge()
        self.message_label = QLabel()
        self.message_label.setWordWrap(True)

        self.calib_btn = QPushButton("기준 자세 저장")
        self.calib_btn.clicked.connect(self._start_calibration)
        self.pause_btn = QPushButton("일시정지")
        self.pause_btn.clicked.connect(self._toggle_pause)
        self.float_btn = QPushButton("상시 게이지 숨기기" if config.FLOATING_GAUGE else "상시 게이지 표시")
        self.float_btn.clicked.connect(self._toggle_floating)
        for b in (self.calib_btn, self.pause_btn, self.float_btn):
            b.setMinimumHeight(40)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        btn_row = QHBoxLayout()
        btn_row.addWidget(self.calib_btn)
        btn_row.addWidget(self.pause_btn)
        btn_row.addWidget(self.float_btn)

        hint = QLabel("Esc: 긴급 정지 (어느 창에서든 동작)")
        hint.setStyleSheet("color:#888;")

        root = QVBoxLayout()
        root.addWidget(self.preview, alignment=Qt.AlignmentFlag.AlignHCenter)
        root.addLayout(status_row)
        root.addWidget(self.gauge)
        root.addWidget(self.message_label)
        root.addLayout(btn_row)
        root.addWidget(hint)
        w = QWidget()
        w.setLayout(root)
        self.setCentralWidget(w)
        self.setFont(QFont("Malgun Gothic", 10))

    def _refresh(self, smoothed):
        m = self.monitor
        if self.camera_error:
            badge(self.posture_label, "감지 실패", COLORS["idle"])
        elif self.calibrating_until is not None:
            badge(self.posture_label, "기준 측정 중", COLORS["warn"])
        elif self.baseline is None:
            badge(self.posture_label, "기준 미설정", COLORS["idle"])
        elif self.paused:
            badge(self.posture_label, "일시정지", COLORS["idle"])
        elif self.away:
            badge(self.posture_label, "자리 비움", COLORS["idle"])
        elif not m.detected:
            badge(self.posture_label, "감지 실패", COLORS["idle"])
        elif m.phase is Phase.INTERVENING:
            badge(self.posture_label, "잠금" if config.INTERVENTION == "lock" else "개입", COLORS["bad"])
        elif m.phase is Phase.SUSPECT and m.severe:
            badge(self.posture_label, f"경고 ({m.time_left:.1f}초 뒤 잠금)", COLORS["bad"])
        elif m.phase is Phase.SUSPECT:
            badge(self.posture_label, f"주의 ({m.time_left:.1f}초 뒤 잠금)", COLORS["warn"])
        else:
            badge(self.posture_label, "정상", COLORS["good"])

        if m.intervening and config.INTERVENTION == "lock":
            badge(self.scroll_label, "작동" if self.input_lock.locked else "작동 (잠금 실패)", COLORS["bad"])
        elif m.intervening:
            badge(self.scroll_label, "작동" if self.target else "작동 (대상 창 없음)", COLORS["bad"])
        else:
            badge(self.scroll_label, "대기", COLORS["idle"])

        gauges = (self.gauge, self.floating.gauge)
        if (smoothed is not None and self.baseline is not None and not self.paused
                and self.calibrating_until is None):
            worst = max(deviations(smoothed, self.baseline))
            for g in gauges:
                g.set_value(worst)
        else:
            for g in gauges:
                g.set_idle(self.posture_label.text())

        if self.camera_error:
            self.message_label.setText(self.camera_error)
        elif self.baseline is None and self.calibrating_until is None:
            self.message_label.setText("바른 자세로 앉아 얼굴과 양 어깨가 보이게 한 뒤 '기준 자세 저장'을 누르세요.")

    # ---------- 입력 ----------
    def _on_frame(self, img: QImage):
        self.preview.setPixmap(QPixmap.fromImage(img).scaled(
            self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def _on_camera_error(self, msg: str):
        self.camera_error = msg
        self._feed(Reading.NONE, None)

    @property
    def away(self) -> bool:
        return (self.missing_since is not None
                and time.monotonic() - self.missing_since >= config.AWAY_TIME)

    def _mark_missing(self, now: float):
        if self.missing_since is None:
            self.missing_since = now

    def _check_frames(self):
        now = time.monotonic()
        if now - self.last_frame > config.FRAME_TIMEOUT:
            self._mark_missing(now)
            self.smoother.reset()
            self._feed(Reading.NONE, None)   # 웹캠 끊김 → 반드시 개입 중지

    def _on_metrics(self, metrics):
        now = time.monotonic()
        self.last_frame = now
        if metrics is None:
            self._mark_missing(now)
            self.smoother.reset()
            self._feed(Reading.NONE, None)
            return
        if self.away:
            self.message_label.setText(
                f"돌아오셨네요. (자리 비움 {format_duration(now - self.missing_since)})")
        self.missing_since = None
        smoothed = self.smoother.add(metrics)

        if self.calibrating_until is not None:
            self.calib_samples.append(metrics)
            if now >= self.calibrating_until:
                self._finish_calibration()

        if self.baseline is None:
            self._feed(Reading.NONE, smoothed)
            return
        self._feed(classify(smoothed, self.baseline), smoothed)

    # ---------- 판단 → 개입 ----------
    def _feed(self, reading: Reading, smoothed):
        now = time.monotonic()
        measuring = not (self.paused or self.calibrating_until is not None
                         or self.baseline is None or self.camera_error)
        if not measuring:
            self.monitor.reset()
            self.monitor.detected = reading is not Reading.NONE
        else:
            self.monitor.update(reading, now)
        self._sync_intervention()

        sample = None
        if measuring and reading is not Reading.NONE:
            neck, face = deviations(smoothed, self.baseline)
            sample = Sample(reading is Reading.GOOD, neck, face)
        self.stats.update(now, sample, self.monitor.intervening, self.away and not self.paused)
        self._refresh(smoothed)

    def _sync_intervention(self):
        want = self.monitor.intervening
        if want and not self.active:
            self.active = True
            self.message_label.setText("")
            self.overlay.show_warning()
            if self.floating.isVisible():
                self.floating.raise_()   # 잠금 화면 위에서도 게이지가 보이게
            if config.INTERVENTION == "lock":
                self.input_lock.lock()
            else:
                self.target = winctl.foreground_target()
                self.scroll_timer.start()
        elif not want and self.active:
            self.message_label.setText("")
            self._stop_intervention()

    def _stop_intervention(self):
        self.active = False
        self.input_lock.unlock()
        self.scroll_timer.stop()
        self.overlay.hide()
        self.target = None

    def _do_scroll(self):
        if self.target is not None and not winctl.scroll(self.target, config.SCROLL_DELTA):
            self.target = None   # 대상 창이 닫히거나 최소화됨 → 스크롤 중단, 경고만 유지

    def _check_esc(self):
        if winctl.esc_pressed() and self.monitor.phase is not Phase.NORMAL:
            self.monitor.reset()   # 타이머 0 → 다시 대기 시간만큼 나빠야 재개입
            self._stop_intervention()
            self.message_label.setText("Esc 긴급 정지: 개입을 멈췄습니다.")
            self._refresh(None)

    # ---------- 버튼 ----------
    def _start_calibration(self):
        self.calib_samples = []
        self.calibrating_until = time.monotonic() + config.CALIBRATION_TIME
        self.calib_btn.setEnabled(False)
        self.message_label.setText(f"바른 자세를 {config.CALIBRATION_TIME:.0f}초간 유지하세요…")
        self._feed(Reading.NONE, None)

    def _finish_calibration(self):
        samples = self.calib_samples
        self.calibrating_until = None
        self.calib_btn.setEnabled(True)
        if len(samples) < 10:
            self.message_label.setText("측정 실패: 얼굴과 양 어깨가 화면에 보이게 앉은 뒤 다시 시도하세요.")
            return
        self.baseline = Baseline(sum(s.neck_ratio for s in samples) / len(samples),
                                 sum(s.face_ratio for s in samples) / len(samples))
        config.save_baseline(self.baseline)
        self.monitor.reset()
        self.message_label.setText("기준 자세를 저장했습니다. 감시를 시작합니다.")

    def _toggle_pause(self):
        self.paused = not self.paused
        self.pause_btn.setText("재개" if self.paused else "일시정지")
        self.message_label.setText("감시를 일시정지했습니다." if self.paused else "감시를 재개했습니다.")
        self._feed(Reading.NONE, None)

    def _toggle_floating(self):
        if self.floating.isVisible():
            self.floating.hide()
        else:
            self.floating.show_at_saved()
        self.float_btn.setText("상시 게이지 숨기기" if self.floating.isVisible() else "상시 게이지 표시")

    def _show_report(self):
        summary = self.stats.summary(time.monotonic())
        if summary["measured_sec"] < 1:
            return   # 기준 미설정 등으로 측정한 적이 없으면 리포트 생략
        try:
            config.append_report(summary)
        except OSError:
            pass
        QMessageBox.information(self, "오늘의 자세 리포트", format_report(summary))

    def closeEvent(self, e):
        self._stop_intervention()
        self.worker.stop()
        self.floating.close()
        self._show_report()
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
