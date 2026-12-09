"""Unit tests for the OpenCV ArUco adapter."""

import cv2
import numpy as np
import pytest

from hik_vision_system.aruco_detector import ArucoDetector


def make_marker_canvas():
    dictionary = cv2.aruco.getPredefinedDictionary(
        cv2.aruco.DICT_4X4_50
    )
    if hasattr(cv2.aruco, "drawMarker"):
        marker = cv2.aruco.drawMarker(dictionary, 0, 200)
    else:
        marker = cv2.aruco.generateImageMarker(dictionary, 0, 200)
    canvas = np.full((300, 300), 255, dtype=np.uint8)
    canvas[50:250, 50:250] = marker
    return canvas


def test_detects_marker_id_and_center():
    markers, _, ids = ArucoDetector().detect(make_marker_canvas())

    assert ids is not None
    assert len(markers) == 1
    assert markers[0]["id"] == 0
    assert markers[0]["center_px"] == pytest.approx([149.5, 149.5])


def test_blank_image_returns_no_detection():
    canvas = np.full((300, 300), 255, dtype=np.uint8)

    markers, _, ids = ArucoDetector().detect(canvas)

    assert markers == []
    assert ids is None


def test_empty_image_is_rejected():
    empty = np.array([], dtype=np.uint8)

    with pytest.raises(ValueError, match="Input image is empty"):
        ArucoDetector().detect(empty)
