# 演示视频录制提纲

只录制真实运行结果。可以剪掉等待时间，但不能补造日志、检测框、FPS 或报告。

## 片段一：统一启动与视觉识别

1. 使用 `ros2 launch hik_vision_system vision_system.launch.py` 启动系统。
2. 用 `ros2 node list` 展示三个节点。
3. 打开 `rqt_image_view`，选择 `/vision/debug_image`。
4. 让海康相机对准 ID 0 标记，展示检测框、ID 和中心坐标。
5. 明显移动标记，展示坐标随位置变化。
6. 展示 `/vision/detections` 的真实 JSON 和监测节点日志。
7. 按一次 `Ctrl+C` 统一退出，展示报告生成路径。

## 片段二：断流与恢复

1. 在三个终端分别启动相机、视觉处理和监测节点。
2. 正常运行约 10 秒。
3. 只停止相机节点，展示监测节点的断流超时和 `stream_lost=True`。
4. 重启相机节点，展示 `Image stream recovered`。
5. 停止监测节点，展示新的 JSON 报告。

## 录制检查

- 画面能看清节点名称、Topic 和关键日志。
- 不展示密码、私人文件或其他无关窗口。
- 不把单帧处理耗时当作平均性能，不把断流期间 FPS 当作正常帧率。
- 原始视频保存在 `~/Videos`，大视频不直接提交 Git。
