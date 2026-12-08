"""메인 창과 감시 흐름(입력 → 판정 → 지속 시간 → 개입 → 회복)."""
import sys
import time
import ctypes

from PySide6.QtGui import QIcon
from posisee.config import resource_path

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel, QMainWindow,
                               QPushButton, QVBoxLayout, QWidget)

from . import config, winctl
from .camera import CameraWorker
from .config import Baseline
from .gauge import COLORS, FloatingGauge, PostureGauge
from .overlay import WarningOverlay
from .posture import (Changes, ChinRest, Classifier, Monitor, Phase, Presence, Reading, Smoother, Thresholds,
                      average, changes, nodding)
from .report import Sample, SessionStats, format_duration
from .report_view import ReportDialog


def badge(label: QLabel, text: str, color: str):
    label.setText(text)
    label.setStyleSheet(f"background:{color}; color:white; border-radius:8px; padding:6px 12px;")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("POSI-SEE")
        self.setWindowIcon(
            QIcon(str(resource_path("assets/posisee.ico"))))

        self.baseline: Baseline | None = config.load_baseline()
        self.auto_calibrate = self.baseline is None   # 최초 실행: 사람이 보이면 바로 기준 측정
        self.sensitivity = config.load_sensitivity()
        self.thresholds = Thresholds.for_level(self.sensitivity)
        self.classifier = Classifier(self.thresholds)
        self.smoother = Smoother()
        self.monitor = Monitor()
        self.last_changes: Changes | None = None   # 미리보기·게이지 표시용 (기준 대비 변화율)
        self.last_smoothed = None
        self.chin = ChinRest()
        self.chin_ratio: float | None = None       # 손-턱 거리 ÷ 어깨 폭 (테스트 표시용)
        self.overlay = WarningOverlay()
        self.paused = False
        self.calibrating_until: float | None = None
        self.calib_samples = []
        self.target = None
        self.input_lock = winctl.InputLock()
        self.active = False   # 개입(경고 + 화면 제어) 실행 중
        self.last_frame = time.monotonic()
        self.camera_error: str | None = None
        self.presence = Presence()
        self.stats = SessionStats(time.monotonic())
        self.floating = FloatingGauge()

        self._build_ui()
        if config.FLOATING_GAUGE:
            self.floating.show_at_saved()

        self.scroll_timer = QTimer(self, interval=config.SCROLL_INTERVAL_MS)
        self.scroll_timer.timeout.connect(self._do_scroll)

        self.rearm_timer = QTimer(self, interval=1000)   # Windows가 조용히 푼 훅 다시 걸기
        self.rearm_timer.timeout.connect(self.input_lock.rearm)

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

        self._refresh()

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

        self.sens_combo = QComboBox()
        for key, label in config.SENSITIVITY_LABELS.items():
            face, neck, tilt = config.SENSITIVITY[key]
            self.sens_combo.addItem(f"{label} (A {face:.0%} / B {neck:.0%} / D {tilt:.2f})", key)
        self.sens_combo.setCurrentIndex(self.sens_combo.findData(self.sensitivity))
        self.sens_combo.currentIndexChanged.connect(self._change_sensitivity)
        self.sens_combo.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        status_row.addWidget(QLabel("민감도"))
        status_row.addWidget(self.sens_combo)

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

    def _refresh(self):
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
        elif m.phase is Phase.SUSPECT and self.chin.touching:
            badge(self.posture_label, f"턱 괴기 ({m.time_left:.1f}초 뒤 잠금)", COLORS["warn"])
        elif m.phase is Phase.SUSPECT:
            badge(self.posture_label, f"나쁜 자세 ({m.time_left:.1f}초 뒤 잠금)", COLORS["warn"])
        else:
            badge(self.posture_label, "정상", COLORS["good"])

        if m.intervening and config.INTERVENTION == "lock":
            badge(self.scroll_label, "작동" if self.input_lock.locked else "작동 (잠금 실패)", COLORS["bad"])
        elif m.intervening:
            badge(self.scroll_label, "작동" if self.target else "작동 (대상 창 없음)", COLORS["bad"])
        else:
            badge(self.scroll_label, "대기", COLORS["idle"])

        gauges = (self.gauge, self.floating.gauge)
        c = self.last_changes
        if c is not None and not self.paused:
            note = "고개 숙임" if nodding(c) else ""
            for g in gauges:
                g.set_value(max(self.thresholds.severity(c)), note)
        else:
            for g in gauges:
                g.set_idle(self.posture_label.text())

        if self.camera_error:
            self.message_label.setText(self.camera_error)
        elif self.baseline is None and self.calibrating_until is None:
            self.message_label.setText("바른 자세로 앉아 얼굴과 양 어깨가 보이게 한 뒤 '기준 자세 저장'을 누르세요.")

    # ---------- 입력 ----------
    def _on_frame(self, img: QImage):
        pix = QPixmap.fromImage(img).scaled(
            self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        if config.SHOW_READOUT:
            self._draw_readout(pix)
        self.preview.setPixmap(pix)

    def _draw_readout(self, pix: QPixmap):
        """테스트용: 미리보기 위에 A·B·C·D 현재값, 기준 대비 변화율, 손-턱 거리, 상태를 표시."""
        if self.camera_error:
            state, color = "감지 실패", COLORS["idle"]
        elif self.chin.touching:
            state, color = "턱 괴기", COLORS["bad"]
        elif self.last_smoothed is None:
            state, color = "감지 실패", COLORS["idle"]
        elif self.classifier.bad:
            state, color = "나쁜 자세", COLORS["bad"]
        else:
            state, color = "정상", COLORS["good"]

        cur, base, c, th = self.last_smoothed, self.baseline, self.last_changes, self.thresholds
        lines = []
        if cur is not None:
            rows = (("A 얼굴", cur.face_ratio, "face_ratio", "face", f"≥{th.face:+.0%}"),
                    ("B 목  ", cur.neck_ratio, "neck_ratio", "neck", f"≤{-th.neck:+.0%}"),
                    ("C 숙임", cur.nod_ratio, "nod_ratio", "nod", f"≥{config.NOD_DEVIATION:+.0%} 메시지"))
            for name, value, base_attr, rate_attr, limit in rows:
                text = f"{name} {value:.3f}"
                if c is not None:
                    text += f" / 기준 {getattr(base, base_attr):.3f}  {getattr(c, rate_attr):+6.1%}  ({limit})"
                lines.append(text)
            text = f"D 기울기 {cur.tilt_ratio:+.3f}"
            if c is not None:
                text += f" / 기준 {base.tilt_ratio:+.3f}  차이 {c.tilt:+.3f}  (±{th.tilt:.2f})"
            lines.append(text)
        if self.chin_ratio is None:
            lines.append("손-턱 거리  -  (턱을 받치는 손 없음)")
        else:
            lines.append(f"손-턱 거리 {self.chin_ratio:.2f}  (<{config.CHIN_TOUCH_RATIO:.2f} 턱 괴기 / "
                         f"≥{config.CHIN_RELEASE_RATIO:.2f} 해제)")

        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setFont(QFont("Consolas", 9))
        box = QRectF(6, 6, pix.width() - 12, 28 + 16 * len(lines))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 150))
        p.drawRoundedRect(box, 6, 6)
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(12, 11, 80, 18), 5, 5)
        p.setPen(Qt.GlobalColor.white)
        p.drawText(QRectF(12, 11, 80, 18), Qt.AlignmentFlag.AlignCenter, state)
        if c is not None and nodding(c):
            p.setPen(QColor(COLORS["warn"]))
            p.drawText(QRectF(100, 11, 200, 18), Qt.AlignmentFlag.AlignVCenter, "고개 숙임")
        p.setPen(Qt.GlobalColor.white)
        for i, text in enumerate(lines):
            p.drawText(QRectF(12, 32 + 16 * i, box.width() - 12, 16), Qt.AlignmentFlag.AlignVCenter, text)
        p.end()

    def _on_camera_error(self, msg: str):
        self.camera_error = msg
        self._feed(Reading.NONE, None)

    @property
    def away(self) -> bool:
        return self.presence.away(time.monotonic())

    def _end_away(self):
        # 자리 비움으로 판정되기 전 AWAY_TIME 동안은 기록되지 않았으니 여기서 더한다.
        if self.away:
            self.stats.away += config.AWAY_TIME
        self.presence.clear()

    def _check_frames(self):
        now = time.monotonic()
        if now - self.last_frame > config.FRAME_TIMEOUT:
            self.presence.missing(now)
            self.smoother.reset()
            self.chin.reset()
            self.chin_ratio = None
            self._feed(Reading.NONE, None)   # 웹캠 끊김 → 반드시 개입 중지

    def _on_metrics(self, obs):
        metrics, self.chin_ratio = obs
        now = time.monotonic()
        self.last_frame = now
        # 턱 괴기를 감지 실패보다 먼저 판단: 손이 얼굴을 가려 눈·입이 안 보여도 실패로 보지 않는다.
        touching = self.chin.update(self.chin_ratio)
        if metrics is None and not touching:
            self.presence.missing(now)
            self.smoother.reset()
            self._feed(Reading.NONE, None)
            return
        if not self.presence.seen(now):   # 오래 비운 뒤 잠깐 잡힌 프레임: 아직 돌아온 게 아님
            self.smoother.reset()
            self._feed(Reading.NONE, None)
            return
        if self.away:
            self.message_label.setText(
                f"돌아오셨네요. (자리 비움 {format_duration(now - self.presence.missing_since)})")
        self._end_away()
        if touching:
            self.smoother.reset()   # 가려진 동안의 지표는 버리고, 손을 떼면 새로 평균
            self._feed(Reading.BAD, None)   # 턱 괴기 = 나쁜 자세 (A·B·C·D 판단은 하지 않음)
            return
        smoothed = self.smoother.add(metrics)

        if self.auto_calibrate and self.calibrating_until is None:
            self.auto_calibrate = False
            self._start_calibration()

        if self.calibrating_until is not None:
            self.calib_samples.append(metrics)
            if now >= self.calibrating_until:
                self._finish_calibration()

        if self.baseline is None:
            self._feed(Reading.NONE, smoothed)
            return
        self._feed(self.classifier.classify(changes(smoothed, self.baseline)), smoothed)

    # ---------- 판단 → 개입 ----------
    @property
    def measuring(self) -> bool:
        return not (self.paused or self.calibrating_until is not None
                    or self.baseline is None or self.camera_error)

    def _feed(self, reading: Reading, smoothed):
        now = time.monotonic()
        measuring = self.measuring
        if not measuring:
            self.monitor.reset()
            self.monitor.detected = reading is not Reading.NONE
        else:
            self.monitor.update(reading, now)
        self._sync_intervention()

        self.last_smoothed = smoothed
        self.last_changes = (changes(smoothed, self.baseline)
                             if smoothed is not None and self.baseline is not None
                             and self.calibrating_until is None else None)
        sample = None
        if measuring and self.chin.touching:
            sample = Sample(good=False, neck=0.0, face=0.0, chin=True)
        elif measuring and reading is not Reading.NONE:
            face, neck, tilt = self.thresholds.severity(self.last_changes)
            sample = Sample(good=reading is Reading.GOOD, neck=neck, face=face, tilt=tilt)
        self.stats.update(now, sample, self.monitor.intervening, self.away and not self.paused)
        self._show_hint()
        self._refresh()

    CHIN_MESSAGE = "턱을 괴지 마세요."
    NOD_MESSAGE = "고개가 숙여졌어요. 고개를 들어 화면을 바라보세요."

    def _show_hint(self):
        """턱 괴기·고개 숙임 안내. 고개 숙임(개입 없음)은 다른 안내 문구를 덮어쓰지 않는다."""
        current = self.message_label.text()
        if self.chin.touching and not self.paused:
            self.message_label.setText(self.CHIN_MESSAGE)
        elif self.last_changes is not None and not self.paused and nodding(self.last_changes):
            if not current or current == self.CHIN_MESSAGE:
                self.message_label.setText(self.NOD_MESSAGE)
        elif current in (self.CHIN_MESSAGE, self.NOD_MESSAGE):
            self.message_label.setText("")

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
                self.rearm_timer.start()
            else:
                self.target = winctl.foreground_target()
                self.scroll_timer.start()
        elif not want and self.active:
            self.message_label.setText("")
            self._stop_intervention()

    def _stop_intervention(self):
        self.active = False
        self.rearm_timer.stop()
        self.input_lock.unlock()
        self.scroll_timer.stop()
        self.overlay.hide()
        self.target = None

    def _do_scroll(self):
        if self.target is not None and not winctl.scroll(self.target, config.SCROLL_DELTA):
            self.target = None   # 대상 창이 닫히거나 최소화됨 → 스크롤 중단, 경고만 유지

    def _check_esc(self):
        if winctl.esc_pressed() and self.monitor.phase is not Phase.NORMAL:
            self.stats.record_esc(during_lock=self.monitor.intervening)
            self.monitor.reset()   # 타이머 0 → 다시 대기 시간만큼 나빠야 재개입
            self._stop_intervention()
            self.message_label.setText("Esc 긴급 정지: 개입을 멈췄습니다.")
            self._refresh()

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
        self.baseline = average(samples)
        config.save_baseline(self.baseline)
        self.classifier.reset()
        self.monitor.reset()
        self.message_label.setText("기준 자세를 저장했습니다. 감시를 시작합니다.")

    def _toggle_pause(self):
        self.paused = not self.paused
        if self.paused:
            self.stats.record_pause()
        self.pause_btn.setText("재개" if self.paused else "일시정지")
        self.message_label.setText("감시를 일시정지했습니다." if self.paused else "감시를 재개했습니다.")
        self._feed(Reading.NONE, None)

    def _change_sensitivity(self):
        self.sensitivity = self.sens_combo.currentData()
        self.thresholds = Thresholds.for_level(self.sensitivity)
        self.classifier = Classifier(self.thresholds)
        self.monitor.reset()
        try:
            config.save_sensitivity(self.sensitivity)
        except OSError:
            pass
        self.message_label.setText(f"민감도: {config.SENSITIVITY_LABELS[self.sensitivity]}")

    def _toggle_floating(self):
        if self.floating.isVisible():
            self.floating.hide()
        else:
            self.floating.show_at_saved()
        self.float_btn.setText("상시 게이지 숨기기" if self.floating.isVisible() else "상시 게이지 표시")

    def _show_report(self):
        self._end_away()
        summary = self.stats.summary(time.monotonic())
        if summary["measured_sec"] < 1:
            return   # 기준 미설정 등으로 측정한 적이 없으면 리포트 생략
        saved_path = None
        try:
            config.append_report(summary)
            saved_path = config.data_dir() / "reports.jsonl"
        except OSError:
            pass
        ReportDialog(summary, self, saved_path=saved_path).exec()

    def closeEvent(self, e):
        self.esc_timer.stop()
        self.watchdog.stop()
        self._stop_intervention()
        self.worker.stop()
        self.floating.close()
        self._show_report()
        super().closeEvent(e)


def main():
    if sys.platform == "win32":
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "DevDay.POSISEE.Application"
        )

    app = QApplication(sys.argv)

    app.setWindowIcon(
        QIcon(str(resource_path("assets/posisee.ico")))
    )

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
