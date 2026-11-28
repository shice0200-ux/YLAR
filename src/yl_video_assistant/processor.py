from dataclasses import dataclass

import cv2
import numpy as np


@dataclass(frozen=True)
class ProcessedFrame:
    image: np.ndarray
    face_count: int


class FaceDetectionProcessor:
    """Detect faces for preview; this processor does not identify or replace them."""

    def __init__(self) -> None:
        cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        self._detector = cv2.CascadeClassifier(cascade_path)
        if self._detector.empty():
            raise RuntimeError(f"Unable to load OpenCV face detector: {cascade_path}")

    def process(self, frame: np.ndarray) -> ProcessedFrame:
        if frame is None or frame.size == 0:
            raise ValueError("Cannot process an empty video frame")

        output = frame.copy()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = self._detector.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(40, 40),
        )
        for x, y, width, height in faces:
            cv2.rectangle(output, (x, y), (x + width, y + height), (64, 210, 110), 2)

        return ProcessedFrame(image=output, face_count=len(faces))
