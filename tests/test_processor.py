import numpy as np
import pytest

from yl_video_assistant.processor import FaceDetectionProcessor


def test_processor_returns_frame_and_face_count() -> None:
    processor = FaceDetectionProcessor()
    frame = np.zeros((120, 160, 3), dtype=np.uint8)

    result = processor.process(frame)

    assert result.image.shape == frame.shape
    assert result.face_count == 0
    assert result.image is not frame


def test_processor_rejects_empty_frame() -> None:
    processor = FaceDetectionProcessor()

    with pytest.raises(ValueError, match="empty video frame"):
        processor.process(np.empty((0, 0, 3), dtype=np.uint8))
