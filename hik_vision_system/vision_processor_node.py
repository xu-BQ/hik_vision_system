"""Subscribe to camera images and publish ArUco detection results."""

import json
import time

import cv2
from cv_bridge import CvBridge
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String

from .aruco_detector import ArucoDetector


class VisionProcessorNode(Node):
    """Run ArUco detection and publish structured results."""

    def __init__(self):
        super().__init__("vision_processor_node")

        self.declare_parameter("dictionary_name", "DICT_4X4_50")
        self.declare_parameter("publish_debug_image", True)

        dictionary_name = self.get_parameter("dictionary_name").value
        self._debug_enabled = self.get_parameter(
            "publish_debug_image"
        ).value

        self._bridge = CvBridge()
        self._detector = ArucoDetector(dictionary_name)
        self._last_ids = None

        self._detection_publisher = self.create_publisher(
            String, "/vision/detections", 10
        )
        self._debug_publisher = None
        if self._debug_enabled:
            self._debug_publisher = self.create_publisher(
                Image, "/vision/debug_image", qos_profile_sensor_data
            )

        self._subscription = self.create_subscription(
            Image,
            "/camera/image_raw",
            self._on_image,
            qos_profile_sensor_data,
        )

        self.get_logger().info(
            f"ArUco processor started with {dictionary_name}; "
            f"debug_image={self._debug_enabled}"
        )

    def _on_image(self, message):
        try:
            start = time.perf_counter()
            gray = self._bridge.imgmsg_to_cv2(
                message, desired_encoding="mono8"
            )
            markers, corners, ids = self._detector.detect(gray)
            processing_ms = (time.perf_counter() - start) * 1000.0

            payload = {
                "stamp": {
                    "sec": message.header.stamp.sec,
                    "nanosec": message.header.stamp.nanosec,
                },
                "frame_id": message.header.frame_id,
                "image_width": message.width,
                "image_height": message.height,
                "detection_count": len(markers),
                "markers": markers,
                "processing_ms": round(processing_ms, 3),
            }
            self._detection_publisher.publish(
                String(data=json.dumps(payload))
            )

            current_ids = sorted(marker["id"] for marker in markers)
            if current_ids != self._last_ids:
                self.get_logger().info(f"Detected marker IDs: {current_ids}")
                self._last_ids = current_ids

            if self._debug_publisher is not None:
                self._publish_debug(message, gray, markers, corners, ids)

        except Exception as exc:
            self.get_logger().error(f"Vision callback failed: {exc}")

    def _publish_debug(self, message, gray, markers, corners, ids):
        debug = cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

        if ids is not None:
            cv2.aruco.drawDetectedMarkers(debug, corners, ids)

            for marker in markers:
                x = int(round(marker["center_px"][0]))
                y = int(round(marker["center_px"][1]))
                center = (x, y)
                cv2.circle(debug, center, 4, (0, 0, 255), -1)
                cv2.putText(
                    debug,
                    f"ID {marker['id']} ({x},{y})",
                    (x + 6, y - 6),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (0, 255, 0),
                    1,
                    cv2.LINE_AA,
                )

        debug_message = self._bridge.cv2_to_imgmsg(
            debug, encoding="bgr8"
        )
        debug_message.header = message.header
        self._debug_publisher.publish(debug_message)


def main(args=None):
    rclpy.init(args=args)
    node = None

    try:
        node = VisionProcessorNode()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
