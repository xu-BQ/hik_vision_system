"""Small OpenCV ArUco wrapper shared by tests and ROS2 nodes."""

import cv2


class ArucoDetector:
    """Detect markers and report IDs with center pixel coordinates."""

    def __init__(self, dictionary_name="DICT_4X4_50"):
        if not hasattr(cv2, "aruco"):
            raise RuntimeError("This OpenCV build has no aruco module")

        dictionary_id = getattr(cv2.aruco, dictionary_name, None)
        if dictionary_id is None:
            raise ValueError(f"Unknown ArUco dictionary: {dictionary_name}")

        self._dictionary = cv2.aruco.getPredefinedDictionary(dictionary_id)

    def detect(self, image):
        """Return marker dictionaries plus data needed for debug drawing."""
        if image is None or image.size == 0:
            raise ValueError("Input image is empty")

        if image.ndim == 2:
            gray = image
        elif image.ndim == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        else:
            raise ValueError(f"Unsupported image shape: {image.shape}")

        corners, ids, _ = cv2.aruco.detectMarkers(gray, self._dictionary)
        markers = []

        if ids is not None:
            for marker_corners, marker_id in zip(corners, ids.reshape(-1)):
                points = marker_corners.reshape(4, 2)
                center = points.mean(axis=0)
                markers.append({
                    "id": int(marker_id),
                    "center_px": [float(center[0]), float(center[1])],
                })

        return markers, corners, ids
