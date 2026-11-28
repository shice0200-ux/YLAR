import numpy as np
import pytest

from yl_video_assistant.processor import FaceFusionProcessor


@pytest.fixture
def processor():
    instance = FaceFusionProcessor()
    yield instance
    instance.close()


def test_processor_rejects_empty_frame(processor) -> None:
    with pytest.raises(ValueError, match="empty video frame"):
        processor.process(np.empty((0, 0, 3), dtype=np.uint8))


def test_fusion_requires_reference_photo(processor) -> None:
    with pytest.raises(ValueError, match="导入一张"):
        processor.process(np.zeros((120, 160, 3), dtype=np.uint8), fuse=True)


def test_disclosure_is_drawn_on_every_fusion_frame() -> None:
    image = np.zeros((180, 640, 3), dtype=np.uint8)

    FaceFusionProcessor._draw_disclosure(image)

    assert np.count_nonzero(image[150:]) > 0


def test_triangle_composite_changes_target_image() -> None:
    source = np.zeros((80, 80, 3), dtype=np.uint8)
    source[10:60, 10:60] = (30, 180, 240)
    target = np.full((80, 80, 3), 80, dtype=np.uint8)
    source_points = np.array(
        [[10, 10], [60, 10], [60, 60], [10, 60]],
        dtype=np.float32,
    )
    target_points = source_points + np.array([5, 5], dtype=np.float32)

    result = FaceFusionProcessor._composite(
        source,
        source_points,
        [(0, 1, 2), (0, 2, 3)],
        target,
        target_points,
    )

    assert result.shape == target.shape
    assert not np.array_equal(result, target)


def test_mesh_triangulation_keeps_only_valid_landmark_indices() -> None:
    points = np.array(
        [[10, 10], [50, 10], [50, 50], [10, 50], [30, 30]],
        dtype=np.float32,
    )

    triangles = FaceFusionProcessor._triangulate(points, 64, 64)

    assert triangles
    assert all(len(set(triangle)) == 3 for triangle in triangles)
    assert all(0 <= index < len(points) for triangle in triangles for index in triangle)
