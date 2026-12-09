"""Monitor image transport, vision timing, and stream interruptions."""

from collections import deque
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import fmean
import time

import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from std_msgs.msg import String


def summarize(values):
    """Return JSON-safe summary values without inventing empty data."""
    if not values:
        return {"count": 0, "mean": None, "min": None, "max": None}

    return {
        "count": len(values),
        "mean": round(fmean(values), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
    }


class VisionMonitorNode(Node):
    """Measure camera reception and processing performance."""

    def __init__(self):
        super().__init__("vision_monitor_node")

        self.declare_parameter("stream_timeout_sec", 2.0)
        self.declare_parameter("report_dir", "~/ros2_ws/reports")

        self._timeout_sec = self.get_parameter("stream_timeout_sec").value
        self._report_dir = Path(
            self.get_parameter("report_dir").value
        ).expanduser()

        self._start_time = time.monotonic()
        self._last_status_time = self._start_time
        self._last_frame_time = None
        self._recent_frames = deque()
        self._intervals_ms = []
        self._processing_ms = []

        self._frame_count = 0
        self._detection_message_count = 0
        self._timeout_events = 0
        self._stream_lost = False
        self._report_written = False

        self._image_subscription = self.create_subscription(
            Image,
            "/camera/image_raw",
            self._on_image,
            qos_profile_sensor_data,
        )
        self._detection_subscription = self.create_subscription(
            String, "/vision/detections", self._on_detections, 10
        )
        self._timer = self.create_timer(0.2, self._on_timer)

        self.get_logger().info(
            f"Monitor started; stream_timeout_sec={self._timeout_sec}"
        )

    def _on_image(self, _message):
        now = time.monotonic()

        if self._last_frame_time is not None:
            self._intervals_ms.append(
                (now - self._last_frame_time) * 1000.0
            )

        self._last_frame_time = now
        self._frame_count += 1
        self._recent_frames.append(now)

        while self._recent_frames and self._recent_frames[0] < now - 5.0:
            self._recent_frames.popleft()

        if self._stream_lost:
            self.get_logger().info("Image stream recovered")
            self._stream_lost = False

    def _on_detections(self, message):
        self._detection_message_count += 1

        try:
            payload = json.loads(message.data)
            processing_ms = float(payload["processing_ms"])
            if processing_ms < 0:
                raise ValueError("processing_ms must be non-negative")
            self._processing_ms.append(processing_ms)
        except (KeyError, TypeError, ValueError) as exc:
            self.get_logger().warning(f"Invalid detection message: {exc}")

    def _window_fps(self):
        if self._stream_lost or len(self._recent_frames) < 2:
            return 0.0

        duration = self._recent_frames[-1] - self._recent_frames[0]
        if duration <= 0:
            return 0.0
        return (len(self._recent_frames) - 1) / duration

    def _on_timer(self):
        now = time.monotonic()
        reference_time = self._last_frame_time or self._start_time

        if (
            now - reference_time > self._timeout_sec
            and not self._stream_lost
        ):
            self._stream_lost = True
            self._timeout_events += 1
            self.get_logger().error(
                f"Image stream timeout exceeded {self._timeout_sec:.1f}s"
            )

        if now - self._last_status_time >= 2.0:
            self._last_status_time = now
            average_processing = (
                fmean(self._processing_ms) if self._processing_ms else 0.0
            )
            self.get_logger().info(
                f"FPS(5s)={self._window_fps():.2f}; "
                f"frames={self._frame_count}; "
                f"processing_avg={average_processing:.3f}ms; "
                f"stream_lost={self._stream_lost}"
            )

    def _write_report(self):
        if self._report_written:
            return

        average_fps = 0.0
        if self._intervals_ms and fmean(self._intervals_ms) > 0:
            average_fps = 1000.0 / fmean(self._intervals_ms)

        report = {
            "report_generated_at": datetime.now(timezone.utc).isoformat(),
            "duration_sec": round(time.monotonic() - self._start_time, 3),
            "frame_count": self._frame_count,
            "detection_message_count": self._detection_message_count,
            "average_receive_fps": round(average_fps, 3),
            "receive_interval_ms": summarize(self._intervals_ms),
            "processing_ms": summarize(self._processing_ms),
            "stream_timeout_sec": self._timeout_sec,
            "stream_timeout_events": self._timeout_events,
            "stream_lost_at_exit": self._stream_lost,
        }

        try:
            self._report_dir.mkdir(parents=True, exist_ok=True)
            filename = datetime.now().strftime(
                "vision_report_%Y%m%d_%H%M%S_%f.json"
            )
            report_path = self._report_dir / filename
            report_path.write_text(
                json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            self._report_written = True
            print(f"Report written: {report_path}", flush=True)
        except Exception as exc:
            print(f"Failed to write report: {exc}", flush=True)

    def destroy_node(self):
        self._write_report()
        return super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = None

    try:
        node = VisionMonitorNode()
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
