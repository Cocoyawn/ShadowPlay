# ShadowPlay v0.6 · 实体阴影交互

**正式搭建发生在物理世界。** 玩家移动积木/障碍物，摄像头与识别模块把影子转换成地图数据，Godot 消费地图并运行角色和游戏。摄像头、标定与阴影提取由独立模块/队友负责，本工程提供对接接口。软件里的形状编辑仅用于离线调试。

## 最简单的启动方式

1. 安装 Godot 4.5.1 Standard（无需 .NET），解压本工程。
2. 在 Godot 项目管理器中选择“导入”，选中 `godot/project.godot`，进入编辑器。
3. **正式模式：按 F5。** 游戏等待 `127.0.0.1:7001` 的阴影地图。未接发送端时没有地形，角色暂停，这是正常状态。
4. **在游戏窗口按 D，随时切换正式游戏 / Demo。** Demo 显示夜景、模拟地图和动态装置，并开放 Tab/铅笔编辑；再次按 D 回到外部阴影输入。也可打开 `debug_demo.tscn` 按 F6 直接试玩。

F5 始终运行正式主场景；F6 运行当前打开的场景。游戏本身只需要 Godot，不需要安装 Python、OpenCV 或 TouchDesigner。队友的识别端按其自己的环境启动。

## Windows 启动摄像头和 Godot

安装 Godot 4.5.1 Standard 和 `uv`。Windows 可用 `winget install --id astral-sh.uv -e` 安装 uv，安装后重新打开 PowerShell。若 PowerShell 启动时遇到 Conda 配置错误，可先执行 `powershell.exe -NoProfile`。

在 PowerShell 中按顺序执行，每条命令单独一行。示例使用本机的安装路径。其他电脑请填写实际项目目录和 Godot 可执行文件路径。

```powershell
Set-Location 'D:\Downloads\shadowplay-godot'
uv sync --project module --locked --python 3.12
if (!(Test-Path 'module/config.json')) { Copy-Item 'module/config.example.json' 'module/config.json' }
uv run --project module python module/run_shadow_detector.py --config module/config.json --list-cameras
$godot = 'D:\Downloads\Godot_v4.5.1-stable_win64.exe\Godot_v4.5.1-stable_win64.exe'
uv run --project module python tools/run_camera.py --godot $godot --source 0 --grid 256 --recalibrate
```

- `--source 0` 对应设备列表中的编号。省略时按配置选择摄像头。Godot 路径必须指向 exe 文件。
- 首次运行或需要重采空场背景时加 `--recalibrate`；沿用背景时可省略。投影时可加 `--projection --fullscreen`。投影模式下只显示玩家和目标，碰撞仍实时更新。
- 在识别窗口按 **R** 进入四角标定，依次点选左上、右上、右下、左下，按 **S** 保存并重采背景。鼠标移入画面后自动出现放大镜，默认 **8 倍**，用 **+ / -** 切换，**空格**刷新冻结画面。详见[幕面标定](docs/SCREEN_CALIBRATION.md)。
- **C** 立即重采背景，**Q** 或 **Esc** 退出识别。在 Godot 按 **D** 切换实时 / Demo。实时模式有有效地图且找到可站立的阴影表面后，角色才会出生。
- `Shadow mask` 窗口显示识别模块的二值图，白色为阴影。发给 Godot 的 SPB3 网格还会经过降采样和对应模式的网格滤波。

如果 Godot 已通过 F5 启动，可从工程根目录单独运行识别端。实时模式只需一个地图发送端。

```powershell
uv run --project module python module/run_shadow_detector.py --godot --config module/config.json --background module/background.png --source 0 --grid 256
```

### 当前识别配置

| 设置 | 当前值和作用 |
|---|---|
| 摄像头采集 | `camera.width/height/fps` 请求 1920×1080、60 FPS。实际尺寸看启动日志，实际采集帧率需单独测量。 |
| 识别画面 | `screen.output_width/output_height` 为 960×540。识别窗口的 FPS 表示整个处理循环的速率。 |
| 空间边界平滑 | `detector.boundary_blur_kernel=1`，已关闭。复制通用示例配置时，若要复现此设置，需要把模板里的 `5` 改为 `1`。 |
| 亮度模式 | 当前为 `brightness`。在 `Shadow controls` 用 `Brightness below` 调整暗区阈值。像素和 Godot 网格仍按配置做时序滤波。 |
| ONNX 模型模式 | 在 `detector` 中设置 `algorithm: "model"` 和 `model_path` 后重启。模型结果按当前帧处理，Godot 网格同样无需累计多帧。 |
| Godot 网格 | 默认 256×144，可用 `--grid 128` 或 `--grid 512` 切换。发送上限为 20 Hz，实际频率受识别循环限制。 |

保存配置后重启识别进程。算法参数和分段耗时见[识别模块说明](module/README.md)，传输格式见[SPB3 协议](docs/PROTOCOL.md)。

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
