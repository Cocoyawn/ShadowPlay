# v0.6 接入提示

Godot 默认等待外部占据图。真实投影可用 `godot --path godot -- --profile=optical`；离线测试用 `--demo` 或 debug_demo.tscn。F3 才是技术调试开关；确认对齐后关闭，避免投影内容干扰识别。

# TouchDesigner 端：安装、节点、标定

## 1. 生成网络

在 TD Textport 中执行以下代码（修改为本机绝对路径）：

```python
exec(open(r"/absolute/path/to/shadowplay-godot/touchdesigner/bootstrap.py", encoding="utf-8").read())
```

脚本只创建 `/project1/shadowplay`，若同名组件已存在会停止，避免覆盖你的改动。

| 节点名 | 原生类型 | 设置 / 作用 |
|---|---|---|
| camera | Video Device In TOP (`videodeviceinTOP`) | 人工选择本机摄像头及采样格式 |
| mask_callbacks | Text DAT | 完整 Script TOP 回调，自动写入本机脚本目录 |
| shadow_mask | Script TOP | 输入接 camera；Callbacks DAT 指向 mask_callbacks |
| collision_out | Null TOP | 输入接 shadow_mask；输出应为 128×72，白实黑空 |
| send_maps | Execute DAT | Frame End=On、Exit=On、Active=On |
| README | Text DAT | 保留本机操作提示 |

bootstrap 使用官方 `COMP.create`、`inputConnectors.connect`、Script TOP callbacks 参数和 Execute DAT frameend 参数；当前未在 TD 应用中测试。若某一构建版本的 UI/API 不兼容，可按表手工建立同名节点，将两个回调文件内容放入对应 DAT，并在文件最上面加 `SHADOWPLAY_DIR = r"你的touchdesigner目录"`。

不需要 OSC、Touch Out CHOP 或 Touch In 节点：这版使用标准 Python socket 发自定义原始 UDP 包，Godot 直接解析。TD 自带的 Python/NumPy即可运行核心；不需要在 TD 内安装 OpenCV。

## 2. 让相机、投影仪、Godot 共用坐标

1. 固定投影仪和相机，使相机看见墙上的整个有效投影区域。物体放在投影仪前，确实能在墙上产生清晰阴影。
2. 将 Godot 移到投影仪，F11 全屏。按 B 显示均匀亮底；移走物体与手。
3. 在 TD 的 camera TOP 中找到亮底区域四个外角的相机像素。**不是幕布的物理边角，也不是黑边外缘，必须是 Godot 有效视口的四角。**
4. 假设相机分辨率 `(W,H)`、某点相机像素为 `(x,y)`，写入归一化点 `(x/(W-1),y/(H-1))`；像素原点左上。四个点按左上、右上、右下、左下填写。
5. 设置 `camera_size: [W,H]`。这会在分辨率变动时让处理停止，避免悄悄用旧标定。
6. 修改 config 后约 1 秒会加载新矩阵。变更 `calibration_id` 后，发送器需要 `restart()`，Godot 要用一致的 `--calibration=N` 重启。

示例（不是你的现场参数）：

```json
"camera_size": [1920,1080],
"camera_corners": [[0.12,0.10],[0.87,0.08],[0.92,0.91],[0.08,0.94]]
```

C 标定模式的十字位于 `(20,20)`、`(1260,20)`、`(1260,700)`、`(20,700)`、中心 `(640,360)`，**这些是内缩检查点，不是 config 中的外角**。先用有效亮底四角标定，再用十字检查内部误差；不得把内缩十字误填成外角。

## 3. 检查上下、左右和白黑极性

把一根物体的阴影只放在左上角，另一个较大的影子放在右下角。`collision_out` 中必须同样“左上小、右下大”，阴影为白色，背景为黑色。再在 Godot 按 F3，比对相同图案。

若相机图像本身上下方向与配置假设不同，切换 `input_bottom_up`；若只是摄像头驱动镜像，优先关闭相机镜像或重新测量相应四角。不要在 TD、发送器、Godot 三处同时翻转。对照不对称标记确认后固定配置。

## 4. 阴影分离参数

| 参数 | 默认值 | 调节建议 |
|---|---:|---|
| dark_on | 0.34 | 空格亮度低于此值开始成为阴影 |
| dark_off | 0.43 | 已占据格亮度高于此值才释放；必须大于 dark_on |
| stable_frames | 2 | 连续一致后改变；大一些稳但响应慢 |
| min_component_cells | 3 | 删除不足该格数的连通块；细长杆仍可保留 |
| exclude_green | true | 尽量排除投影的小方块 |
| use_background | false | 改为参考背景相对亮度模式 |
| send_hz | 30 | 最大网络发送速率；不等于相机帧率 |

先固定曝光、增益、白平衡，再调阈值。配置值是 NumPy 读回的 RGB范围 `[0,1]`，工作色彩空间会影响阈值；它不是与任何摄像头都通用的“最佳参数”。建议先只移动一根杆，观察轮廓是否跟随，再增加复杂结构。

开启 `use_background` 后，先移走物体、在 Godot 按 B，再在 TD Textport 执行：

```python
op('/project1/shadowplay/mask_callbacks').module.capture_background()
```

参考背景仅保存在内存。改配置后 Pipeline 会重新创建，需重新采集。背景未采集时停止发图，Godot 超时冻结。`use_background=false` 模式不需要背景采集。

## 5. 看接收和应用状态

在 TD Textport 执行：

```python
op('/project1/shadowplay').fetch('shadowplay_status', {})
```

重点字段：`received_sequence`、`applied_sequence`、`rectangles`、`error`、`stale`。接收序号增长但应用序号不变时，检查几何错误；完全没有状态时，检查 Godot是否运行、7001端口是否一致。

变更 host/port/calibration_id/send_hz 后重新启动发送器：

```python
op('/project1/shadowplay/send_maps').module.restart()
```

新会话需等待旧发送停止约 1 秒，或在 Godot 按 U。若同时运行 mock_sender.py，应先关掉它。只有一个生产者应控制地图。

## 6. 初次验收顺序

1. 不接相机，用 debug_demo.tscn 或 --demo 验证跑、滚、跳；正式 F5 启动等待外部发送器。
2. 外部 mock_sender 发图，验证 UDP状态回包；停发，检查 1 秒后冻结。
3. TD 相机静态阴影，检查 collision_out 极性与方向。
4. 标定四角，检查左上、中心、右下三处相同阴影对齐。
5. 关闭 Godot F3 调试画面，接回真实投影闭环。
6. 移动物体，确认地图跟随；让方块站在杆上，撤杆后应下落。
7. 测杆的最小宽度、移动速度、手遮挡、曝光变化；记录真实摄像头到投影的延迟。

**未验证的环节：**TD 原生节点生成器、GPU 读回的实际方向和耗时、摄像头停帧检测、真实投影干扰。这份脚本不是原视频的 `.toe` 项目，也不声称已在你现场的设备上运行。
