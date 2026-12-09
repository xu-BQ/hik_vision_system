"""Publish Mono8 frames from a Hikrobot MVS camera."""

from array import array

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image

from .mvs_camera import MvsCamera


class HikCameraNode(Node):
    """Acquire camera frames and publish sensor_msgs/Image."""

    def __init__(self):
        super().__init__("hik_camera_node")

        self.declare_parameter(
            "sdk_python_dir", "/opt/MVS/Samples/64/Python/MvImport"
        )
        self.declare_parameter("device_index", 0)
        self.declare_parameter("frame_id", "camera_optical_frame")
        self.declare_parameter("grab_timeout_ms", 1000)

        sdk_dir = self.get_parameter("sdk_python_dir").value
        device_index = self.get_parameter("device_index").value
        self._frame_id = self.get_parameter("frame_id").value
        self._grab_timeout_ms = self.get_parameter("grab_timeout_ms").value

        self._camera = MvsCamera(sdk_dir, device_index)
        self._camera.open()

        self._publisher = self.create_publisher(
            Image, "/camera/image_raw", qos_profile_sensor_data
        )
        self._timer = self.create_timer(0.001, self._grab_once)

        self.get_logger().info(
            f"Opened {self._camera.model_name}; "
            "publishing /camera/image_raw as mono8"
        )

    def _grab_once(self):
        try:
            frame = self._camera.read_frame(self._grab_timeout_ms)
        except Exception as exc:
            self.get_logger().error(f"Frame conversion failed: {exc}")
            self._timer.cancel()
            return

        if frame is None:
            code = self._camera.last_error & 0xFFFFFFFF
            self.get_logger().warning(f"No camera frame: 0x{code:08x}")
            return

        message = Image()
        message.header.stamp = self.get_clock().now().to_msg()
        message.header.frame_id = self._frame_id
        message.height, message.width = frame.shape
        message.encoding = "mono8"
        message.is_bigendian = False
        message.step = frame.shape[1]
        message.data = array('B', frame.tobytes())
        self._publisher.publish(message)

    def destroy_node(self):
        self._camera.close()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None

    try:
        node = HikCameraNode()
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
