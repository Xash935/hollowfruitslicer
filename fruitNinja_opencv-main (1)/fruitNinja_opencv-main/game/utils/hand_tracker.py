import os
import urllib.request

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hand_landmarker.task")

HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17),
]

# (fingertip, middle joint) pairs for index, middle, ring and pinky
FINGERS = [(8, 6), (12, 10), (16, 14), (20, 18)]


def _dist(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


class HandTracker:
    """
    Tracks the hand with MediaPipe's HandLandmarker. track() returns the index fingertip.
    After each call, is_fist says whether the hand is a closed fist and palm_center holds
    the palm position (x, y between 0 and 1), or None if no hand is visible.
    """

    def __init__(self):
        if not os.path.exists(MODEL_PATH):
            print("Downloading hand tracking model (one time, about 8 MB)...")
            urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

        options = vision.HandLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_path=MODEL_PATH),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.7,
            min_hand_presence_confidence=0.7,
            min_tracking_confidence=0.7,
        )
        self.landmarker = vision.HandLandmarker.create_from_options(options)
        self._timestamp_ms = 0
        self.is_fist = False
        self.palm_center = None

    def track(self, frame):
        self.is_fist = False
        self.palm_center = None

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)

        self._timestamp_ms += 33
        results = self.landmarker.detect_for_video(mp_image, self._timestamp_ms)

        hand_position = None
        if results.hand_landmarks:
            landmarks = results.hand_landmarks[0]
            h, w = frame.shape[:2]
            points = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]

            for a, b in HAND_CONNECTIONS:
                cv2.line(frame, points[a], points[b], (0, 255, 0), 2)
            for p in points:
                cv2.circle(frame, p, 4, (0, 0, 255), -1)

            # Fist: every fingertip is closer to the wrist than its middle joint
            wrist = points[0]
            curled = sum(1 for tip, pip in FINGERS if _dist(points[tip], wrist) < _dist(points[pip], wrist))
            self.is_fist = curled == 4

            self.palm_center = (landmarks[9].x, landmarks[9].y)
            hand_position = landmarks[8]  # index finger tip

        return hand_position