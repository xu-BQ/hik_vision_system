# ROS2 视觉传感器集成与实时监测系统

基于 ROS2 Humble、海康 MVS SDK 和 OpenCV，完成海康工业相机图像接入、
ROS2 图像发布、ArUco 检测、运行指标监测、断流报警及 JSON 报告生成。

本项目定位为两天可演示的系统集成 MVP，不包含模型训练、手眼标定、
三维位姿估计、机械臂抓取或 MoveIt2。

## 1. 已验证环境

| 项目 | 实际版本或型号 |
|---|---|
| 操作系统 | Ubuntu 22.04.5 LTS，x86_64 |
| ROS | ROS2 Humble |
| Python | 3.10.12 |
| OpenCV | 4.5.4，包含 ArUco |
| 相机 | Hikrobot MV-CE013-80UM，USB 连接 |
| MVS 客户端 | 5.1.1 |
| 工业相机 SDK | 4.9.0.3 |
| 实际图像 | 1280×1024，Mono8 |

MVS 官方下载中心：
https://www.hikrobotics.com/cn/machinevision/service/download/

## 2. 系统架构

```mermaid
flowchart LR
    Camera[海康 MV-CE013-80UM] --> SDK[MVS Python SDK]
    SDK --> CameraNode[hik_camera_node]
    CameraNode -->|/camera/image_raw| Processor[vision_processor_node]
    CameraNode -->|/camera/image_raw| Monitor[vision_monitor_node]
    Processor -->|/vision/detections| Monitor
    Processor -->|/vision/debug_image| Viewer[rqt_image_view]
    Monitor --> Report[JSON 运行报告]
```

### 节点职责

- `hik_camera_node`：管理 SDK 生命周期，采集 Mono8 图像并添加 ROS Header。
- `vision_processor_node`：完成 CvBridge 转换、ArUco 检测、结果发布和调试图像。
- `vision_monitor_node`：统计接收 FPS、接收间隔、处理耗时、断流事件并生成报告。

### Topic

| Topic | 类型 | 说明 |
|---|---|---|
| `/camera/image_raw` | `sensor_msgs/msg/Image` | Mono8 原始图像，使用 SensorData QoS |
| `/vision/detections` | `std_msgs/msg/String` | JSON 检测结果，每帧发布，包括空结果 |
| `/vision/debug_image` | `sensor_msgs/msg/Image` | BGR8 标注图像，可通过参数关闭 |

检测 JSON 包含图像时间戳、尺寸、检测数量、标记 ID、中心像素坐标和
`processing_ms`。处理耗时包括 CvBridge 转换和 ArUco 检测，不包含
调试图像绘制与发布。

## 3. 安装与构建

### 3.1 安装 MVS

本项目验证的安装包为 `MVS-5.1.1_x86_64_20261016.deb`，安装位置为
`/opt/MVS`：

```bash
sudo dpkg -i MVS-5.1.1_x86_64_20261016.deb
```

如使用其他版本，需要同步修改 `sdk_python_dir` 和实际安装包名称。

### 3.2 安装 ROS2 依赖

```bash
sudo apt update
sudo apt install -y \
  python3-colcon-common-extensions \
  python3-opencv \
  python3-numpy \
  ros-humble-cv-bridge \
  ros-humble-rqt-image-view
```

### 3.3 构建

假设包位于 `~/ros2_ws/src/hik_vision_system`：

```bash
source /opt/ros/humble/setup.bash
cd ~/ros2_ws
colcon build --packages-select hik_vision_system
source install/setup.bash
```

## 4. 启动与演示

### 4.1 一键启动

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 launch hik_vision_system vision_system.launch.py
```

Launch 会为相机进程补充 `/opt/MVS/bin` 动态库路径。停止时按一次
`Ctrl+C`，三个节点应统一退出，监测节点生成报告。

### 4.2 查看检测结果

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 topic echo --field data /vision/detections
```

### 4.3 显示 ArUco 标记和调试图像

项目附带 `DICT_4X4_50` 的 ID 0 标记：

```bash
xdg-open ~/ros2_ws/src/hik_vision_system/docs/markers/aruco_4x4_50_id0.png
ros2 run rqt_image_view rqt_image_view
```

在图像查看器中选择 `/vision/debug_image`，将海康相机对准标记。
标记应完整、清晰，并保留白色静区。

## 5. 参数配置

配置文件为 `config/vision_params.yaml`：

- `sdk_python_dir`：MVS Python 接口目录。
- `device_index`：MVS 枚举到的 USB 相机序号。
- `frame_id`：图像坐标系名称。
- `grab_timeout_ms`：SDK 单次取图超时。
- `dictionary_name`：ArUco 字典。
- `publish_debug_image`：是否发布调试图像。
- `stream_timeout_sec`：图像断流判定阈值。
- `report_dir`：JSON 报告目录。

## 6. 断流测试

分别运行三个节点时，可通过停止和重启 `hik_camera_node` 验证：

1. 正常运行，监测节点持续输出窗口 FPS 和处理耗时。
2. 停止相机节点，超过阈值后出现 `Image stream timeout`。
3. 重启相机节点，出现 `Image stream recovered`。
4. 停止监测节点，生成包含断流事件的报告。

`average_receive_fps` 和接收间隔统计包含测试期间的人为断流间隔，因此
不能直接作为相机正常状态下的最大帧率。性能结论必须同时注明分辨率、
运行设备、测试时长和断流场景。

## 7. 自动化测试

```bash
cd ~/ros2_ws
colcon test --packages-select hik_vision_system --event-handlers console_direct+
colcon test-result --verbose
```

当前实测：8 项测试，7 项通过，1 项版权检查跳过，0 errors、0 failures。
测试覆盖 ArUco ID 与中心坐标、空图像、无标记场景和监测统计函数。

## 8. 实测记录

- `docs/reports/stream_recovery_report.json`：真实停止并恢复相机的报告。
- `docs/reports/launch_normal_report.json`：统一 Launch 启动和退出的报告。
- `docs/reports/rdk_launch_normal_report.json`：RDK 连续运行报告。
- `docs/reports/rdk_stream_recovery_report.json`：RDK 断流恢复报告。

这些报告保留原始数值，未用于夸大相机帧率或识别稳定性。

## 9. 当前边界

- 当前仅适配海康 USB MVS 相机和 Mono8 输出。
- ROS Header 使用主机时间，不是相机硬件曝光时间戳。
- 检测结果使用 JSON 字符串，尚未定义自定义 ROS 消息。
- RDK X3 已完成 ARM64 部署、断流恢复及 systemd 重启验收；部署配置假定用户为 sunrise，其他设备需调整路径和用户名。
- 演示证据采用真实终端截图；截图不替代可复现运行和原始报告。

## 10. 已验证的简历描述

基于 ROS2 Humble 与海康 MVS SDK 搭建工业相机视觉数据链路，实现
1280×1024 Mono8 图像采集及 `sensor_msgs/Image` 发布；使用 OpenCV 完成
ArUco 标记检测，输出目标 ID、中心像素坐标及处理耗时；实现图像接收
FPS、消息间隔、断流超时与恢复监测，支持统一 Launch、自动化测试和
JSON 运行报告。完成 RDK X3 ARM64 部署及 systemd 开机启动，兼容
OpenCV 4.5.4/4.11 ArUco 接口，并优化大图像消息赋值。RDK 连续运行
报告记录 1074 帧、平均接收 9.206 FPS；断流恢复报告记录 1 次断流，
退出时已恢复。

## 11. 演示照片

以下照片保存自项目实际运行过程：

- [统一 Launch 启动与节点列表](docs/images/01_launch_nodes.png)
- [海康图像上的 ArUco 检测与结果 Topic](docs/images/02_aruco_detection.png)
- [图像断流报警及恢复日志](docs/images/03_stream_recovery.png)
- [监测节点生成的 JSON 报告](docs/images/04_json_report.png)

照片仅用于演示，原始监测数值以 `docs/reports` 中的 JSON 报告为准。

## 12. RDK X3 部署

ARM64 安装、构建、systemd、重启验收和性能排障记录见
[docs/deploy/RDK_X3.md](docs/deploy/RDK_X3.md)。
