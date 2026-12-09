"""Launch the complete Hikrobot vision monitoring system."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    package_share = get_package_share_directory("hik_vision_system")
    params_path = os.path.join(
        package_share, "config", "vision_params.yaml"
    )

    camera_ld_path = "/opt/MVS/bin"
    existing_ld_path = os.environ.get("LD_LIBRARY_PATH", "")
    if existing_ld_path:
        camera_ld_path += ":" + existing_ld_path

    return LaunchDescription([
        Node(
            package="hik_vision_system",
            executable="hik_camera_node",
            name="hik_camera_node",
            parameters=[params_path],
            additional_env={"LD_LIBRARY_PATH": camera_ld_path},
            output="screen",
        ),
        Node(
            package="hik_vision_system",
            executable="vision_processor_node",
            name="vision_processor_node",
            parameters=[params_path],
            output="screen",
        ),
        Node(
            package="hik_vision_system",
            executable="vision_monitor_node",
            name="vision_monitor_node",
            parameters=[params_path],
            output="screen",
        ),
    ])
