# ShadowPlay v0.6 · 实体阴影交互

**正式搭建发生在物理世界。** 玩家移动积木/障碍物，摄像头与识别模块把影子转换成地图数据，Godot 消费地图并运行角色和游戏。摄像头、标定与阴影提取由独立模块/队友负责，本工程提供对接接口。软件里的形状编辑仅用于离线调试。

## 最简单的启动方式

1. 安装 Godot 4.5.1 Standard（无需 .NET），解压本工程。
2. 在 Godot 项目管理器中选择“导入”，选中 `godot/project.godot`，进入编辑器。
3. **正式模式：按 F5。** 游戏等待 `127.0.0.1:7001` 的阴影地图。未接发送端时没有地形，角色暂停，这是正常状态。
4. **在游戏窗口按 D，随时切换正式游戏 / Demo。** Demo 显示夜景、模拟地图和动态装置，并开放 Tab/铅笔编辑；再次按 D 回到外部阴影输入。也可打开 `debug_demo.tscn` 按 F6 直接试玩。

F5 始终运行正式主场景；F6 运行当前打开的场景。游戏本身只需要 Godot，不需要安装 Python、OpenCV 或 TouchDesigner。队友的识别端按其自己的环境启动。

## 启动亮度阴影识别 + 游戏

已将你提供的 [ShadowPlay/module](https://github.com/Cocoyawn/ShadowPlay/tree/main/module) 接入本工程，来源版本及本地改动见 [module/UPSTREAM.md](module/UPSTREAM.md)。保留原亮度算法、阈值调节和四角标定；新增直接发送二值地图的 SPB3 接口。

在工程根目录运行（安装 `uv` 后）：

```bash
uv sync --project module --locked --python 3.12
uv run --project module python tools/run_camera.py --source 0
```

启动器同时打开 Godot 和识别预览；macOS 自动寻找 Applications / Downloads 下的 Godot.app，其他位置或 Windows 使用 `--godot "/实际路径/Godot"`。`--source 0` 指摄像头编号，外接设备可改成 `1` 等；不指定时按配置选择。加入 `--fullscreen` 全屏启动。关闭游戏、识别窗口按 Q 或终端 Ctrl+C 会结束两个进程。识别异常退出时保留游戏窗口，可按 D 进入 Demo；修复错误后重新运行启动器。

- **游戏窗口：D 切换正式 / Demo，← / → 移动，Space 跳跃。** 摄像头进程继续运行，Demo 不应用外部地图；切回正式立即清空试玩地形，等待新的识别快照。试玩中编辑的物体会保留。
- **幕面标定**可通过 `--calibration-method four-corner`（默认，四角标定）或 `--calibration-method checkerboard`（OpenCV ChArUco 棋盘标定）选择。在识别窗口按 R 可重做当前方法。操作、保存位置与验收步骤见[幕面标定方案](docs/SCREEN_CALIBRATION.md)。
- **四角标定模式：在识别窗口按 R 选择投影区域四角，依次左上、右上、右下、左下，然后按 S 保存；C 重采背景；Q 退出。** 首次启动清空投影区域，等待采样；标定期间暂停发送，游戏会因断流冻结。角点保存到 `module/config.json`。
- 用 `Brightness below` 滑块调整亮度阈值（默认 120），低于阈值视为阴影。建议让识别预览留在电脑屏幕，Godot 放到投影屏幕，四角只包含投影区域。
- 默认以 20 Hz 发送 256×144 完整地图；`--grid 128` / `--grid 512` 可选其他精度。Godot 适配配置默认保留孔洞，复用原算法的去噪和平滑；预览显示接收端应用序号与错误。
- 正式画面默认使用 `camera` 监视配置：亮底，直接显示重建地形、玩家和目标；D 切到 Demo 恢复夜景。真正投影时加 `--projection`（等价于 Godot 的 `--profile=optical`），只投玩家和目标，避免把界面再次识别为阴影。显式 `--profile` / `--view` 不随 D 改变。
- **mask 白色 = 实心碰撞，黑色 = 空白，包括内部孔洞。** 新窗口 `Godot collision map - white is solid` 显示实际发送的栅格。预览中的 `Solid cells sent / game` 可对照两端数量，接收存在少量帧延迟。
- 首次出生和跌出画面后的重生会寻找真实阴影上有足够宽度、头顶空间的表面。空图或没有可站立表面时等待新阴影，不添加假地面，也不反复从固定坐标掉落。

如果 Godot 已经通过 F5 启动，只运行识别端：

```bash
uv run --project module python module/run_shadow_detector.py --godot --source 0
```

可复制 `module/config.godot.example.json` 为 `module/config.json` 再调整参数；已有配置优先，不会覆盖。改变摄像头或投影位置后，在识别预览按 R 重做几何标定。`--recalibrate` 或 C 用于重采背景。请只运行一个发送端，勿同时启动旧 `backend.service`。真实摄像头曝光、软阴影和投影闭环仍需现场调试。

## 命令行启动

以下命令都在解压后的 `shadowplay-godot` 目录运行。`godot` 表示 Godot 可执行文件；若没加 PATH，换成完整路径。

```bash
# 正式：外部地图输入 + 可见碰撞地形的亮底监视画面
godot --path godot

# 离线调试：模拟地图和手动编辑
godot --path godot -- --demo

# 投影：亮底，仅显示玩家和目标；同一地图物理照常运行
godot --path godot -- --profile=optical --fullscreen
```

macOS 示例（Godot.app 位于“应用程序”）：

```bash
cd "/你的解压路径/shadowplay-godot"
"/Applications/Godot.app/Contents/MacOS/Godot" --path godot -- --demo
```

Windows PowerShell 示例（把 exe 路径换为你下载的版本）：

```powershell
cd "D:\你的解压路径\shadowplay-godot"
& "D:\Applications\Godot_v4.5.1-stable_win64.exe" --path godot -- --demo
```

## 图层与实时导出

| 名称 | 内容 | 输出背景 |
|---|---|---|
| `background` | 夜景、月亮、远景 | 不透明 |
| `terrain` | 由输入阴影地图生成的美术地形 | 透明 |
| `player` | 方块本体 | 透明 |
| `targets` | 光种、终点、游戏目标标记 | 透明 |
| `effects` | 光晕、拖尾、收集、跳跃/通关特效 | 透明 |
| `ui` | 图标、调试编辑控件 | 透明 |
| `mask` | 实际碰撞占据图，白实黑空 | 纯黑白、不透明 |
| `debug` | 诊断文字、标定十字 | 透明；F3/C 决定内容 |

```bash
# 正式接入：实时导出指定图层，目标 15 fps
godot --path godot -- --export-layers=player,targets,mask --export-dir="/absolute/path/ShadowPlay-output" --export-fps=15

# 不接摄像头验证导出
godot --path godot -- --demo --export-layers=terrain,player,effects,mask --export-dir="/absolute/path/ShadowPlay-output" --export-fps=10

# 只在主窗口显示玩家 + 目标；不影响导出层及碰撞
godot --path godot -- --view=player,targets
```

每次导出在指定目录内创建一个 `run_...` 子目录，实际路径打印到控制台。消费者读取该目录的 `latest.json`，再加载其中同一帧的 PNG 路径。文件全部写完后才发布清单，避免读到半帧。默认只保留最新两组已发布快照（写入中可能多一组）；加入 `--export-sequence` 则保留全部帧。

F4 开始/停止导出；未指定目录时使用 Godot 用户数据目录下的 `exports`。F3 查看导出帧数与错误。导出分辨率固定 1280×720，保留 Alpha；目标帧率 1—30，实际速率取决于选中层数、GPU 读回和 PNG 写盘。写盘在工作线程，忙时跳过快照，不堆积无限队列。它是可移植的连续文件输出，不是已实现的 Spout/Syphon/NDI 视频流。

完整契约、透明合成约定和纹理扩展点见 `docs/LAYERS.md`。

## 给负责识别模块的队友

只需输出已标定的二值占据图。游戏不要求识别模块提供积木类型，不需要“物体编辑对象”接口。

- 固定逻辑画布 1280×720；左上原点，x 向右、y 向下。
- 输入分辨率支持 128×72 / 256×144 / 512×288，1 表示实心阴影，0 表示空白。
- 发完整地图快照至 `127.0.0.1:7001`，默认建议 20 Hz；校准 ID 默认 1。
- `integrations/shadowplay_sender.py` 是无第三方依赖的最小 Python 发送适配器；可以直接复制给队友。
- 保留原 TouchDesigner SPB2；新增适配器发 SPB3。只运行一个地图生产者。

```python
from integrations.shadowplay_sender import ShadowMapSender

sender = ShadowMapSender(port=7001, calibration_id=1)
# 每收到一张新的、已映射到游戏坐标的阴影图时：
sender.send(mask.reshape(-1), width=256, height=144)
# mask 必须是 0/1，而不是 0/255；sender 应跨帧复用。
print(sender.poll_status())
# 程序退出时：sender.close()
```

不接相机快速验证正式接口（仅需要 Python 标准库）：先按 F5 启动游戏，再在工程目录执行：

```bash
python integrations/shadowplay_sender.py --seconds 30
```

它只发送一条测试地面，不进行摄像头识别。接入正式数据后不会添加测试地面、固定起点平台或其他隐藏支撑。上游停止发送超过 1 秒，角色冻结；数据恢复后继续。

详见 `docs/INPUT_INTERFACE.md`、`docs/PROTOCOL.md`。已有 `backend/` 与 `touchdesigner/` 保留作参考/调试，正式 Godot 主场景不依赖它们的 HTTP 服务，也不会启动相机。

## 扩展试玩地图

离线试玩路线从左下方出发，穿过整幅画面后沿上层折返，在左上方抵达终点。平台、环形障碍和动态装置分别设计尺寸；角色尺寸与跳跃参数保持原有手感。

- 风车：四片缓慢旋转的叶片，具有真实碰撞。
- 牛顿摆：五个带关节约束的刚体摆球，依靠碰撞传递运动；玩家可以碰触摆球。
- 升降台：右侧上下移动的平台，可站立搭乘。

Esc 暂停或进入编辑模式时，装置暂停；R 重开会重置摆球。动态装置只在离线试玩中启用。全屏启动：

```bash
/Users/coco/Downloads/Godot.app/Contents/MacOS/Godot --path godot -- --demo --fullscreen
```

也可运行后按 F11 切换全屏。

## 操作

| 场景 | 操作 |
|---|---|
| 模式切换 | D 切换正式游戏 / Demo；长按不会连续切换 |
| 正式/调试游玩 | 左右箭头移动（A 仍可向左）；Space/W/↑ 跳跃；空中再按二段跳 |
| 正式/调试游玩 | 短按低跳、长按高跳；Q/E 滚动；R 重开 |
| 通用 | Esc 暂停/恢复；F11 全屏；F1 隐藏 UI；F4 导出 |
| 声音 | M 静音/恢复；启动加 `--mute` 可默认静音 |
| 诊断 | F3 显示诊断；C 标定十字；B 空白；U 解锁输入源 |
| 出生点调试 | F3 开启后 Shift+左键设置出生点 |
| 仅离线调试 | Tab/铅笔编辑，拖动阴影，滚轮缩放，Q/E 旋转，Delete 删除 |
| 仅启用调试工具后 | F2 切换模拟/外部输入 |

正式模式不会显示铅笔/物体工具栏。实时改变现实物体不需要按任何软件“搭建”按钮。

### Xbox 手柄

手柄通过 USB 或蓝牙连接并被系统识别后，游戏接收 Godot 标准手柄输入。按键使用 Xbox 布局；支持运行中连接和断开，无需修改地图或识别组件。第一次操作手柄后显示对应按键提示。

| 手柄操作 | 功能 |
|---|---|
| 左摇杆或右摇杆左右 | 左右移动，支持轻推慢走；两个摇杆同时输入时取偏移较大者 |
| A | 跳跃、二段跳；短按低跳、长按高跳 |
| 按住 X / RB | 顺时针旋转方块；编辑时旋转选中物体 |
| 按住 LB | 反向旋转 |
| Y | Demo / 现实模式切换，长按不重复切换 |
| B | 进入/退出地图编辑；适用于 Demo 和可编辑的调试后端，现实摄像头地图保持只读 |
| Menu / Start | 暂停/恢复 |
| View / Back | 重开当前关卡 |
| 方向键左右 | 游玩时移动；编辑时选择上一个/下一个物体 |
| 方向键上下 | 编辑时放大/缩小选中物体 |

编辑模式自动选中第一个物体，两个摇杆均可上下左右移动选中物体。摇杆死区为 22%，死区以外连续映射速度。空闲手柄不会覆盖键盘输入；断开手柄或游戏失焦会清除手柄运动状态。单人游玩锁定首次有效输入的手柄，断开后其他手柄可接管。当前已通过模拟手柄事件与真实 Godot 物理测试，尚未在实体 Xbox 手柄上验证具体系统配对与设备映射。

方块运动带有青绿到淡金的渐隐柔光拖尾，归属 `effects` 层；重生或安全位置迁移会清空轨迹。落地、撞墙与顶碰使用柔和的真实钢琴采样，在舒适中音区变化，相邻碰撞不重复同一音级，并参考当前背景音乐段落选音；持续贴墙和静止接触不会连续触发。通关播放一次轻柔的收束琶音。

背景采用 Scott Buckley 的《Moonlight》，约 4 分 14 秒的钢琴与弦乐作品，低音量循环播放；暂停、编辑或等待输入时降低音量，窗口失焦时淡出。钢琴采样为 Alexander Holm 的 Salamander Grand Piano。音乐与采样已随工程附带，离线可用。署名保留在本文档及 [音频署名](godot/audio/CREDITS.md) 中。PNG 导出只包含画面，音频在游戏内播放。

## 光学与合成

默认 `--profile=auto`：正式输入用 `camera` 亮底监视（显示真实地形），Demo 用 `night` 夜景。也可显式指定 `--profile=night`、`--profile=camera`、`--profile=optical` 或 `--view`，这些覆盖设置不随模式切换；同一外部地图仍可渲染夜景并独立导出透明玩家层、黑白碰撞图。深色夜景不适合直接投影后再用亮度阈值识别。

自动验证使用测试视频，尚未完成真实摄像头与投影仪的现场闭环验收。文件输出经过真实 Godot 渲染验证；高帧率原生纹理传输和现场光学对齐需继续联调。`demo.mp4` 是上一版模拟玩法演示，不代表本版正式启动入口。

## 音乐署名

“Moonlight” by Scott Buckley — released under CC BY 4.0. www.scottbuckley.com.au

来源：https://www.scottbuckley.com.au/library/moonlight/  
许可：https://creativecommons.org/licenses/by/4.0/

Piano: “Salamander Grand Piano v3” by Alexander Holm — CC BY 3.0 Unported.  
来源：https://github.com/sfzinstruments/SalamanderGrandPiano  
许可：https://creativecommons.org/licenses/by/3.0/

采样柔化与变调说明见 `godot/audio/CREDITS.md`。署名不显示在游戏画面中。
