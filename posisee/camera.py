"""웹캠 입력(OpenCV) + 특징점 추출(MediaPipe Pose Landmarker) 작업 스레드.

영상은 메모리에서만 처리하며 저장하거나 전송하지 않는다.
"""
import time

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions
from mediapipe.tasks.python import vision
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from . import config
from .posture import DRAW_POINTS, compute_chin_ratio, compute_metrics


class CameraWorker(QThread):
    frame_ready = Signal(QImage)
    metrics_ready = Signal(object)   # (Metrics | None(감지 실패), 손-턱 거리 비율 | None)
    error = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._running = True

    def stop(self):
        self._running = False
        self.wait(3000)

    def run(self):
        cap = cv2.VideoCapture(config.CAMERA_INDEX, cv2.CAP_DSHOW)
        if not cap.isOpened():
            self.error.emit("웹캠을 열 수 없습니다.")
            return
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)

        options = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(config.MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
        )
        try:
            landmarker = vision.PoseLandmarker.create_from_options(options)
        except Exception as e:  # 모델 파일 누락 등
            cap.release()
            self.error.emit(f"자세 인식 모델을 불러올 수 없습니다: {e}")
            return

        t0 = time.monotonic()
        last_ts = -1
        failures = 0
        try:
            while self._running:
                ok, frame = cap.read()
                if not ok:
                    failures += 1
                    if failures > 30:
                        self.error.emit("웹캠 연결이 끊겼습니다.")
                        break
                    self.msleep(30)
                    continue
                failures = 0

                frame = cv2.flip(frame, 1)  # 거울 모드
                h, w = frame.shape[:2]
                if w > config.FRAME_WIDTH:
                    frame = cv2.resize(frame, (config.FRAME_WIDTH, int(h * config.FRAME_WIDTH / w)))
                    h, w = frame.shape[:2]
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                ts = int((time.monotonic() - t0) * 1000)
                if ts <= last_ts:
                    ts = last_ts + 1
                last_ts = ts
                result = landmarker.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), ts)

                landmarks = result.pose_landmarks[0] if result.pose_landmarks else None
                self.metrics_ready.emit((compute_metrics(landmarks, w, h), compute_chin_ratio(landmarks, w, h)))

                if landmarks is not None:
                    for i in DRAW_POINTS:
                        lm = landmarks[i]
                        if (getattr(lm, "visibility", 1.0) or 0.0) < config.MIN_VISIBILITY:
                            continue
                        cv2.circle(rgb, (int(lm.x * w), int(lm.y * h)), 5, (0, 200, 120), -1)
                img = QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888).copy()
                self.frame_ready.emit(img)
        finally:
            landmarker.close()
            cap.release()
