# 阴影地图输入接口 v0.6

职责边界：外部模块负责相机采集、光学问题、阴影分割、标定与重采样；Godot 负责校验地图、生成碰撞、角色物理、玩法与分层渲染。正式输入只有占据图，不要求对方使用本项目的 Python 视觉后端、HTTP 对象接口或任何物体编辑器。

## 最小约定

| 项目 | 值 |
|---|---|
| 坐标系 | 逻辑画布 1280×720；左上原点 |
| 图像大小 | 128×72、256×144 或 512×288 |
| 数据 | row-major，0=空白、1=实心；孔洞保持 0 |
| 每格物理尺寸 | 10、5 或 2.5 个逻辑像素 |
| 接收地址 | UDP `127.0.0.1:7001`；目前仅同机 |
| 校准 ID | 默认 1；两端一致 |
| 帧频 | 建议 20 Hz；快照独立，允许丢中间帧 |
| 时间 | capture_ms 为生产者单调时钟毫秒低 32 位 |
| 顺序 | 一个会话递增 sequence；重启用新 session |

逻辑映射已由上游完成，Godot 不再二次翻转/旋转。不在游戏端猜摄像头角点。图片文件、RGB 摄像头帧、轮廓列表不能直接作为 SPB3；如果对方输出的是它们，应在其发送适配器中变成占据图。

## 可复制的接口

`integrations/shadowplay_sender.py` 只依赖 Python 标准库。建立一次 Sender，跨帧复用 socket 和 session。

```python
from integrations.shadowplay_sender import ShadowMapSender
with ShadowMapSender(port=7001, calibration_id=1) as stream:
    while running:
        mask = upstream.get_shadow_mask()  # 此行由识别模块实现
        stream.send((mask > 0).astype('uint8').reshape(-1), 256, 144)
        status = stream.poll_status()
```

纯 Python 列表或 bytes 也可以传入；长度必须 width×height，值必须 0/1。发送器不会隐式反转黑白。此示例中的 upstream 是接口占位，不是已实现的相机模块。

协议字节布局见 `PROTOCOL.md`。若上游使用其他语言，可按同一 32 字节小端头自行封包，无需导入 Python。原 SPB2 128×72 的 TouchDesigner 发送器继续可用。

## Godot 侧语义

本地已接入 `module/run_shadow_detector.py --godot`：上游 `ShadowDetector.detect()` 的 `observation.mask`（0/255）经面积重采样、二值化、MSB-first 打包，直接发送 SPB3。没有轮廓到填充多边形的往返转换，因此适配器不会填平孔洞。默认 Godot 配置 `fill_holes=false`，已有用户配置仍优先；旧 JSON 轮廓输出（8765）保留，但不能直接送入 Godot 的 7001 端口。

适配器 `module/shadow_detector/godot.py` 默认 256×144、20 Hz、calibration_id=1，仅同机 loopback。采集停止或标定暂停时不会重发缓存图，超过 1 秒由游戏冻结；状态回包在识别预览中显示。macOS/Linux 支持按摄像头编号启动，Windows 保留原名称发现逻辑。

游戏窗口 D 切换来源；切回正式时清空 Demo 几何、会话和应用序号，等待新帧。Demo 仍接收并丢弃外部快照，不让其修改试玩地图；切换不会启动/关闭相机进程。

`receiver.gd` 校验包和会话；`main.apply_cells(cells,sequence,width,height)` 只能在游戏主线程/物理更新阶段使用；`terrain.apply_map` 生成碰撞。收到帧只表示输入有效，最终应查看回报的 applied_sequence。

异常时：坏帧丢弃；过密噪声导致超过 1800 矩形时保留旧几何并冻结；断流 >1 秒冻结；新阴影覆盖角色时在附近找安全位置，找不到则冻结。移除阴影会移除支撑，游戏不会添加保底平台。

`status` 回包包括 session、received_sequence、applied_sequence、grid、mesh_updates、rectangles、frozen、stale、error、cube，以及图层导出状态。回包发往生产者的 UDP 源端口。它便于联调，不代表已经测得摄像头到投影的整体延迟。

关卡目标仍是固定样例位置。正式模式首次出生、重开和跌出画面后，以出生点配置为偏好寻找真实占据图上的可站立表面，支持轻微曲面并检查头顶空间；找不到时 `waiting_support=true`，等待后续地图改变。不会为贴合关卡补画假平台。移除支撑仍会让正在游玩的角色自然下落。状态增加 `solid_cells`（实际应用的占据格数量）用于与发送端核对。默认 camera 显示地形，显式 optical 只显示玩家/目标；显示不影响碰撞。
