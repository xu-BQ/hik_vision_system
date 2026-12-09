# RDK X3 部署记录

## 已验证环境

- 设备：Hobot X3 PI / RDK X3，aarch64
- 系统：Ubuntu 22.04.5 LTS
- ROS2：Humble，Python 3.10.12
- 相机：Hikrobot MV-CE013-80UM，USB3，1280×1024 Mono8
- MVS：5.1.1 Linux aarch64，工业相机 SDK 4.9.0.3
- 板端 OpenCV：4.11.0

## 1. 安装 MVS

从海康官方下载中心选择 `MVS V5.1.1 (Linux)(aarch64)`，不要使用 x86 或 x86_64 包。安装后确认：

- SDK Python 接口：`/opt/MVS/Samples/aarch64/Python/MvImport`
- 核心库：`/opt/MVS/lib/aarch64`
- 官方示例：`/opt/MVS/Samples/aarch64/Python/General/GrabImage/GrabImage.py`

先用官方示例验证普通用户能枚举相机并取图，再启动 ROS2。

## 2. 构建项目

```bash
mkdir -p "$HOME/ros2_ws/src"
cd "$HOME/ros2_ws/src"
git clone https://github.com/xu-BQ/hik_vision_system.git
cd hik_vision_system

sed -i 's#/opt/MVS/Samples/64/Python/MvImport#/opt/MVS/Samples/aarch64/Python/MvImport#g' \
  config/vision_params.yaml

cd "$HOME/ros2_ws"
source /opt/ros/humble/setup.bash
colcon build --packages-select hik_vision_system
source install/setup.bash
colcon test --packages-select hik_vision_system
colcon test-result --verbose
```

当前代码同时兼容 OpenCV 旧版 `detectMarkers/drawMarker` 与新版
`ArucoDetector/generateImageMarker`，不需要降级 OpenCV。

如果板端访问 GitHub 出现 TLS 错误，可在可访问 GitHub 的主机上创建
Git Bundle，再通过 SCP 传到 RDK 克隆。

## 3. 统一启动

```bash
cd "$HOME/ros2_ws"
source /opt/ros/humble/setup.bash
source install/setup.bash
export LD_LIBRARY_PATH=/opt/MVS/lib/aarch64:$LD_LIBRARY_PATH
ros2 launch hik_vision_system vision_system.launch.py
```

单独运行节点时必须显式加载参数文件，否则会使用节点内的默认 SDK 路径：

```bash
ros2 run hik_vision_system hik_camera_node --ros-args \
  --params-file "$HOME/ros2_ws/src/hik_vision_system/config/vision_params.yaml"
```

## 4. 配置 systemd

仓库中的 `hik_vision_system.service` 使用以下实际路径和用户：

- 用户：`sunrise`
- 工作空间：`/home/sunrise/ros2_ws`
- MVS：`/opt/MVS`

环境不同的机器需要先修改服务文件。

```bash
sudo cp docs/deploy/hik_vision_system.service \
  /etc/systemd/system/hik_vision_system.service
sudo systemctl daemon-reload
sudo systemctl enable --now hik_vision_system.service
```

常用命令：

```bash
systemctl status hik_vision_system.service --no-pager
journalctl -u hik_vision_system.service -f
sudo systemctl restart hik_vision_system.service
sudo systemctl stop hik_vision_system.service
```

服务使用 SIGINT 停止，以便 Launch 和监测节点正常退出并写入报告。
`Restart=on-failure` 只处理服务异常退出，不代表相机节点级自动恢复。

## 5. 实测记录

### 连续运行

`docs/reports/rdk_launch_normal_report.json`：

- 运行时长：117.678 秒
- 图像帧数：1074
- 检测消息：1053
- 平均接收帧率：9.206 FPS
- 断流事件：0
- 退出时断流：False

### 人为断流与恢复

`docs/reports/rdk_stream_recovery_report.json`：

- 图像帧数：416
- 检测消息：423
- 断流事件：1
- 退出时断流：False
- 平均接收帧率：6.442 FPS，包含人为断流，不能作为正常性能

已完成 systemd 真实重启验收：重新启动 RDK 后，服务自动运行，未手工
启动节点即可读取检测 Topic。

## 6. ARM 性能问题记录

RDK 初次运行时，原始图像与检测结果均约为 0.62 FPS。独立 SDK 连续取图
平均约 107 ms，说明主要瓶颈不在相机采集。

微基准测试显示：

- `message.data = frame.tobytes()` 赋值约 1629.545 ms
- 对应 `publish()` 约 2.119 ms
- `array('B', frame.tobytes())` 赋值约 3.055 ms
- 对应 `publish()` 约 1.966 ms

将原始 Mono8 和 BGR 调试图像的消息数据改为 `array` 后，本次完整链路
实测恢复到约 9.30 FPS。上述数字均为本机、本次负载下的实测结果，不作为
其他硬件或配置的性能保证。

无显示器的 SSH/systemd 环境中可能出现 `XOpenDisplay Fail`；本次实测中
该提示未阻塞 SDK 取图和 ROS2 节点运行。
