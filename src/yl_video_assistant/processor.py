from __future__ import annotations

from dataclasses import dataclass
from importlib.resources import files
from typing import Any, Protocol, Sequence

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python.vision.core.image import Image as MpImage
from mediapipe.tasks.python.vision.core.image import ImageFormat
from mediapipe.tasks.python import vision


class FaceLandmark(Protocol):
    x: float
    y: float


@dataclass(frozen=True)
class ProcessedFrame:
    image: np.ndarray
    face_count: int
    fusion_applied: bool


class FaceFusionProcessor:
    """Landmark-driven single-face compositing with an always-visible disclosure."""

    def __init__(self) -> None:
        model_path = str(
            files("yl_video_assistant").joinpath("models", "face_landmarker.task")
        )
        base_options = mp.tasks.BaseOptions(model_asset_path=model_path)
        self._image_landmarker = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.IMAGE,
                num_faces=2,
            )
        )
        self._video_landmarker = vision.FaceLandmarker.create_from_options(
            vision.FaceLandmarkerOptions(
                base_options=base_options,
                running_mode=vision.RunningMode.VIDEO,
                num_faces=2,
            )
        )
        self._source_image: np.ndarray | None = None
        self._source_points: np.ndarray | None = None
        self._triangles: list[tuple[int, int, int]] = []
        self._timestamp_ms = 0

    def set_reference_face(self, image: np.ndarray) -> None:
        if image is None or image.size == 0:
            raise ValueError("参考照片为空。")
        result = self._image_landmarker.detect(self._to_mp_image(image))
        if len(result.face_landmarks) != 1:
            raise ValueError("参考照片必须且只能包含一张清晰正脸。")

        points = self._pixel_points(result.face_landmarks[0], image.shape)
        triangles = self._triangulate(points, image.shape[1], image.shape[0])
        if not triangles:
            raise RuntimeError("无法为参考照片生成面部网格。")
        self._source_image = image.copy()
        self._source_points = points
        self._triangles = triangles

    def process(self, frame: np.ndarray, fuse: bool = False) -> ProcessedFrame:
        if frame is None or frame.size == 0:
            raise ValueError("Cannot process an empty video frame")
        if fuse and (self._source_image is None or self._source_points is None):
            raise ValueError("请先导入一张包含单张人脸的参考照片。")

        result = self._video_landmarker.detect_for_video(
            self._to_mp_image(frame),
            self._timestamp_ms,
        )
        self._timestamp_ms += 34
        faces = result.face_landmarks
        output = frame.copy()
        fusion_applied = False

        if fuse:
            if len(faces) == 1:
                target_points = self._pixel_points(faces[0], frame.shape)
                output = self._composite(
                    self._source_image,
                    self._source_points,
                    self._triangles,
                    frame,
                    target_points,
                )
                fusion_applied = True
        else:
            for landmarks in faces:
                points = self._pixel_points(landmarks, frame.shape).astype(np.int32)
                x, y, width, height = cv2.boundingRect(points)
                cv2.rectangle(
                    output,
                    (x, y),
                    (x + width, y + height),
                    (64, 210, 110),
                    2,
                )

        if fuse:
            self._draw_disclosure(output)
        return ProcessedFrame(
            image=output,
            face_count=len(faces),
            fusion_applied=fusion_applied,
        )

    def close(self) -> None:
        self._image_landmarker.close()
        self._video_landmarker.close()

    @staticmethod
    def _to_mp_image(image: np.ndarray) -> Any:
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        return MpImage(image_format=ImageFormat.SRGB, data=rgb)

    @staticmethod
    def _pixel_points(
        landmarks: Sequence[FaceLandmark],
        shape: tuple[int, ...],
    ) -> np.ndarray:
        height, width = shape[:2]
        return np.asarray(
            [
                (
                    np.clip(point.x * width, 0, width - 1),
                    np.clip(point.y * height, 0, height - 1),
                )
                for point in landmarks
            ],
            dtype=np.float32,
        )

    @staticmethod
    def _triangulate(
        points: np.ndarray,
        width: int,
        height: int,
    ) -> list[tuple[int, int, int]]:
        if width < 3 or height < 3:
            return []
        bounded = points.copy()
        bounded[:, 0] = np.clip(bounded[:, 0], 1, width - 2)
        bounded[:, 1] = np.clip(bounded[:, 1], 1, height - 2)
        subdivision = cv2.Subdiv2D((0, 0, width, height))
        for x, y in bounded:
            try:
                subdivision.insert((float(x), float(y)))
            except cv2.error:
                continue

        triangles: set[tuple[int, int, int]] = set()
        for triangle in subdivision.getTriangleList():
            indices: list[int] = []
            valid = True
            for vertex in triangle.reshape(3, 2):
                distances = np.linalg.norm(bounded - vertex, axis=1)
                index = int(np.argmin(distances))
                if distances[index] > 1.5:
                    valid = False
                    break
                indices.append(index)
            if valid and len(set(indices)) == 3:
                triangles.add(tuple(indices))
        return sorted(triangles)

    @classmethod
    def _composite(
        cls,
        source: np.ndarray,
        source_points: np.ndarray,
        triangles: list[tuple[int, int, int]],
        target: np.ndarray,
        target_points: np.ndarray,
    ) -> np.ndarray:
        height, width = target.shape[:2]
        warped = np.zeros_like(target)
        for indices in triangles:
            source_triangle = source_points[list(indices)]
            target_triangle = target_points[list(indices)]
            source_rect = cv2.boundingRect(source_triangle)
            target_rect = cv2.boundingRect(target_triangle)
            sx, sy, sw, sh = source_rect
            tx, ty, tw, th = target_rect
            if min(sw, sh, tw, th) <= 0:
                continue
            if sx < 0 or sy < 0 or tx < 0 or ty < 0:
                continue
            if sx + sw > source.shape[1] or sy + sh > source.shape[0]:
                continue
            if tx + tw > width or ty + th > height:
                continue

            source_local = source_triangle - np.array([sx, sy], dtype=np.float32)
            target_local = target_triangle - np.array([tx, ty], dtype=np.float32)
            transform = cv2.getAffineTransform(source_local, target_local)
            warped_triangle = cv2.warpAffine(
                source[sy : sy + sh, sx : sx + sw],
                transform,
                (tw, th),
                flags=cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REFLECT_101,
            )
            mask = np.zeros((th, tw), dtype=np.uint8)
            cv2.fillConvexPoly(mask, np.rint(target_local).astype(np.int32), 255)
            roi = warped[ty : ty + th, tx : tx + tw]
            cv2.copyTo(warped_triangle, mask, roi)

        hull = cv2.convexHull(np.rint(target_points).astype(np.int32))
        mask = np.zeros((height, width), dtype=np.uint8)
        cv2.fillConvexPoly(mask, hull, 255)
        center = tuple(np.rint(hull.reshape(-1, 2).mean(axis=0)).astype(int))
        return cv2.seamlessClone(warped, target, mask, center, cv2.NORMAL_CLONE)

    @staticmethod
    def _draw_disclosure(image: np.ndarray) -> None:
        height, width = image.shape[:2]
        banner_height = max(34, height // 14)
        cv2.rectangle(
            image,
            (0, height - banner_height),
            (width, height),
            (18, 18, 18),
            thickness=-1,
        )
        cv2.putText(
            image,
            "AI FACE COMPOSITE - AUTHORIZED SOURCE",
            (12, height - max(10, banner_height // 3)),
            cv2.FONT_HERSHEY_DUPLEX,
            max(0.45, min(width, height) / 900),
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
