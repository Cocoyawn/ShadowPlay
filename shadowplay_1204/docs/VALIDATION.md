# Windows 阴影识别分段计时

使用当前 OpenCV 4.14.0 环境和 1920×1080 合成帧，统计 120 帧的各阶段中位耗时。960×540 识别画面的透视变换约 3 ms，预览叠字绘制约 6.5 ms，网格转换、滤波和打包在发布轮次约 10 ms。空间边界平滑开启时，识别约 32 ms，其中平滑约 17 ms。关闭后识别约 17.5 ms。若保留平滑并将识别画面改为 640×360，识别约 15 ms。

上述统计未包含实体摄像头读帧、窗口显示、UDP 传输和 Godot 更新。识别预览的 FPS 是整个识别循环的速率。Godot 回包的 `mesh_ms` 对应地形应用步骤，端到端延迟须单独测量。

下方保留各版本的历史验证记录。

# Xbox 手柄输入（2026-10-30）

新增独立 `gamepad_input.gd`，使用 Godot 标准 Xbox 布局。左右摇杆均控制水平移动；A 跳跃/松键截跳，X/RB 顺时针旋转、LB 反向旋转，Y 切换来源，B 切换编辑，Menu 暂停、View 重开。编辑时摇杆移动物体、方向键选择与缩放；摄像头地图保持只读。支持 22% 连续死区、按键边沿防重复、断开/失焦清理以及键盘手柄混用。UI 在手柄首次操作后显示按键提示。

macOS / Godot 4.5.1 实测：`test_gamepad.gd` 通过 `Input.parse_input_event()` 注入标准事件，图形模式 27 项通过，包含真实刚体移动、跳跃、旋转和编辑后碰撞重建。模式切换回归 15 项、完整试玩关卡回归 20 项通过。截图 `previews/gamepad.png` 已检查提示与画面。尚未连接实体 Xbox 手柄验证 USB/蓝牙配对和设备映射，不将模拟事件测试视为硬件验收。

```bash
godot --headless --path godot --script res://tests/test_gamepad.gd
```

# 实时地图显示与出生位置修复（2026-10-30）

正式模式默认从 optical 改为 camera：亮底并显示实际接收的碰撞地形，避免“收到地图但窗口看起来空白”。首次出生、重开和掉出画面后寻找真实 mask 上有足够宽度及头顶空间的表面，支持轻微曲面；没有可站立表面时等待，不无限循环掉落，不添加假平台。显式 `--projection` / `--profile=optical` 保留纯投影输出。发送预览与状态回包增加实际占据格数量和等待支撑状态；显式 `--godot` 不再受旧 JSON 的 `send_udp=false` 静默阻止。

实际验证：

- `test_live_map.gd` 10 项通过：偏离旧出生点的悬空平台真实落地、白实黑空逐格一致、跌落后重生、移除支撑、空图不循环重生、曲面与细杆区分。
- `test_shadow_module.py` 真实测试视频 → 原识别 CLI → UDP → Godot 通过；验证实际角色站在偏心平台、两端占据格数量相等、环内孔洞与移除阴影。测试配置特意关闭旧 JSON UDP 开关，确认 `--godot` 仍正确发送。
- 图形模式实跑截图 `previews/live-map.png`，确认地图可见、孔洞空白、角色站在真实平台。
- 对本机已有 `module/background.png` 相机帧做离线亮度识别，再发送到真实 Godot：8,334 个占据格两端一致、325 个碰撞矩形、角色实际落地。没有打开新摄像头采集，也没有导出该相机帧；此检查不代替实时运动测试。
- 模式切换 15 项、协议碰撞 32 项、试玩完整关卡 20 项回归通过；Python 38 项通过（含首次 macOS 授权等待与拒绝处理）。

摄像头首次授权处理：等待系统授权决定后重开设备；拒绝/超时给出设置指引，识别异常退出时保留游戏供 Demo 使用。授权状态测试使用模拟响应，没有自动更改系统权限。实时运动摄像头和投影现场验收仍需用户环境验证。

# D 模式切换与亮度识别初次接入（2026-10-30，历史记录）

引入用户的 `Cocoyawn/ShadowPlay/module`（固定提交见 `module/UPSTREAM.md`），保留亮度分割并新增直接发送 mask 的 SPB3 适配器。游戏窗口 D 切换正式 / Demo，默认正式亮底、试玩夜景；显式图层配置仍独立。新增 `tools/run_camera.py` 一起启动识别与游戏。

macOS / Apple M2 / Godot 4.5.1 / Python 3.12 实际验证：

- `module/tests`：34 项通过，包括原识别算法、标定和相机选择测试，以及新增三档 SPB3 真 UDP 收发、MSB 位序、孔洞、限频、状态回包、macOS/Linux 相机编号与初始化失败清理。
- `test_mode_switch.gd`：15 项通过，检查 D、按键重复/释放、清空试玩地形和动态碰撞、错误重置、编辑保留、真实 UDP 恢复地图、显示覆盖设置保持。D 不再兼任向右移动。
- `tools/test_shadow_module.py`：真实测试视频 → 原组件 CLI 亮度识别 → SPB3 → Godot → 状态回传，共 50 个快照。验证环内孔洞、地面、阴影消失后无残余支撑、输出限频、EOF 不重发缓存、断流冻结；不涉及实体相机。
- 一键启动器使用 90 帧测试视频，在图形模式真实启动 Godot 和 OpenCV 预览并正常退出；没有打开实体摄像头。
- 回归 `run_tests.gd` 32 项、`test_atelier.gd` 20 项、`test_playground.gd` 14 项通过。试玩物理路线仍正常通关。
- `test_layers.gd` 图形模式与 PNG 校验通过：八层、透明 Alpha、二值 mask、主显示与导出隔离。
- `tools/test_input_interface.py` 外部输入回归通过；`tools/test_service_game.py` 旧 HTTP 后端兼容回归 6 项通过，包括切换 512×288 与断流恢复。本机代理会拦截 localhost HTTP，测试时设置 `NO_PROXY=127.0.0.1,localhost`。

测试发现 macOS 默认 UDP 发送缓冲不足以承载 512×288 完整位图（18,464 字节），已在新适配器及现有 Python 发送器中增大发送缓冲。真实摄像头权限、曝光、软阴影、投影反馈与现场角点对齐尚未验收。

```bash
cd module
uv run python -m pytest tests -q
cd ..
uv run --project module python tools/test_shadow_module.py --godot /path/to/Godot
godot --headless --path godot --script res://tests/test_mode_switch.gd
```

# 扩展试玩与动态装置（2026-10-30）

移除游戏内音乐署名面板，署名保留在 README 与音频文档中。新增 `playground_map.gd` 定义覆盖左右边缘及上层的折返路线，独立设计平台与物体尺寸。加入实际碰撞的风车、五球牛顿摆和升降平台；角色着地判断改为相对支撑物速度，使上升平台上的角色可以正常站立与跳跃。

macOS / Apple M2 / Godot 4.5.1 验证：

- `test_playground.gd`：14 项通过，包括摆球传递运动、约束稳定、升降台搭乘、暂停恢复、空白显示和切回外部模式时关闭装置碰撞。右端摆球横向位移约 59.47 px，杆长最大偏差约 0.051 px。
- `test_atelier.gd`：20 项通过，输入驱动完成九次中途落地、三枚光种和终点，没有重生或安全位置搬运。
- `run_tests.gd`：32 项通过，参考后端与 Godot 栅格一致性、输入协议及碰撞回归正常。
- `test_feedback.gd`：17 项通过；`test_feel.gd`：22 项通过，原有跳跃高度、二段跳与缓冲输入正常。
- `test_layers.gd` 与 PNG 校验：八层真实渲染输出通过，透明 Alpha、纯黑白 mask 和主窗口/导出隔离正常；动态装置纳入地形与遮罩。
- 图形全屏实跑并保存通关画面，确认没有署名面板，音频预览记录 10 次碰撞与一次终点收尾。

预览：`previews/playground.png`、`previews/playground-fullscreen.png`。前述钢琴更新中的“游戏内署名”属于历史记录，现已按当前设计移除。

# 钢琴交互音景更新（2026-10-30，历史记录）

本次默认音景替换了下方初版的合成铃声和 32 秒循环：背景为 Scott Buckley 的《Moonlight》，碰撞为经过柔化处理的 Salamander Grand Piano 采样，终点新增一次性钢琴收尾。来源与许可见 `godot/audio/CREDITS.md`。

macOS / Apple M2 / Godot 4.5.1：`test_soundscape.gd` 18 项、`test_feedback.gd` 17 项、`test_atelier.gd` 20 项，共 55 项通过。4096 次选音覆盖全部 128 个背景音高参考区间，检查相邻音级不重复、C3–C5 音域、音量上限、密集碰撞衰减、静音/暂停和终点重触发防护。真实物理路线确认到达终点时只触发一次收尾，重开可再次触发。

图形模式运行 `preview_soundscape.gd`，录得 15 秒真实游戏音频（4 次碰撞、1 次终点收尾），保存了通关画面并检查署名显示。录音峰值 0.140、RMS 0.0223，无削波；样本高频和起止包络经过检查。没有将自动检查视为长期主观试听或现场音响验收。音高参考表为频谱分析结果，不能视为完整和弦转录。

```bash
godot --headless --path godot --script res://tests/test_soundscape.gd
godot --headless --path godot --script res://tests/test_feedback.gd
godot --headless --path godot --script res://tests/test_atelier.gd
godot --path godot --script res://tests/preview_soundscape.gd
```

# 运动拖尾与静夜音景初版验证（2026-10-30，历史记录）

环境：macOS / Apple M2 / Godot 4.5.1。新增反馈检查 17 项通过，原有手感与碰撞精度检查 22 项通过。使用真实物理接触检查落地、撞墙、顶碰发声，静止及持续贴墙不重复发声；检查重生清空拖尾、冻结后拖尾消散、静音/恢复、暂停降低背景音量及完整 32 秒循环区间。

使用图形模式运行 `tests/preview_feedback.gd`，检查了实际跳跃轨迹的渐变拖尾；正常运行无脚本或绘图错误。合成 WAV 已检查峰值和循环边界，没有削波。音色与现场响度仍以实际试听为准。本次没有重跑分层 PNG 导出或相机/投影闭环。

```bash
godot --headless --path godot --script res://tests/test_feedback.gd
godot --headless --path godot --script res://tests/test_feel.gd
godot --path godot --script res://tests/preview_feedback.gd -- --preview=/absolute/path/trail.png
```

# v0.6 输入职责与图层导出验证

本轮使用 Godot 4.5.1、Linux、GL Compatibility / llvmpipe 真实图形渲染。不是只检查节点命名或 Z 顺序。

| 检查 | 结果 |
|---|---|
| 默认启动 + 无第三方依赖发送器 | 通过：正式入口接受 SPB3，source=EXTERNAL，editable=false，只有输入地面 |
| 撤销所有输入阴影 | 通过：碰撞矩形降至 0，无示例平台混入 |
| 离线玩法回归 | 18 项通过：编辑、触摸输入、二跳路线、三光种、检查点、完成，未发生路线重生/强制搬运 |
| SPB2 实际发送器兼容 | 5 项通过：更新、几何复用、全图阻塞、断流与恢复 |
| 八层真实导出 | 通过：每层 1280×720，透明层有有效 Alpha，玩家层顶部没有 UI 像素 |
| 遮罩纯度 | 通过：只有 RGBA(0,0,0,255) 与 RGBA(255,255,255,255) |
| Alpha 合成约定 | 通过：发现透明 Viewport 原生预乘 Alpha 后，增加解析 pass 转为 straight PNG，并检查半透明边缘 RGB |
| 显示与导出独立 | 通过：主窗口 optical 隐藏地形时，terrain/背景仍可单独导出，碰撞仍存在 |
| 连续发布与保留 | 通过：连续发布 4 组完整八层快照，Godot 进程内确认仅留最后两组已发布帧 |
| 离线独立场景 | debug_demo.tscn 可直接启动；正式 main.tscn 仍等待上游 |

复验命令（工程根目录）：

```bash
python tools/test_input_interface.py --godot /path/to/Godot
godot --headless --path godot --script res://tests/test_atelier.gd
python tools/test_end_to_end.py --godot /path/to/Godot
# 导出测试必须有图形显示，不能用 --headless：
godot --path godot --script res://tests/test_layers.gd -- --test-output=/absolute/test-output
# 查看上一个命令打印的 run 目录；此 QA 工具需要 Pillow 与 NumPy：
python tools/validate_layer_export.py /absolute/test-output/run_...
```

尚未现场验证：摄像头/投影光学闭环、Windows/macOS 的图层文件发布行为与目标帧率、实际合成软件接入。原生 Spout/Syphon/NDI 尚未实现，只提供共享世界的 ViewportTexture 扩展点。参考 OpenCV 后端不是本轮必需依赖；下方 v0.5 记录属于历史测试，不能代替本轮硬件验收。

---

# v0.5 验证记录

环境：Godot 4.5.1 stable / Linux x86_64，Python 3.12，NumPy 2.3.5，OpenCV headless 4.14.0。GL Compatibility 使用 llvmpipe 软件渲染。以下是本次实现实际运行的验证，不是未来验收承诺。

| 验证 | 结果 | 关键证据 |
|---|---|---|
| Python 后端 + TD 管线 | 15 个测试通过 | 三档打包解包、孔洞、对象与参数校验、HTTP 原子失败、背景/滞回/绿色排除、真实 UDP 回报 |
| Godot 协议/碰撞/物理 | 32 项通过 | SPB2/SPB3、拒绝坏包、会话、孔洞面积、噪声保护、新旧实体区分、跳跃、滚动、移除支撑 |
| 手感与精度 | 22 项通过 | 长按跳高 121.5 px、短按约 42.85 px；二跳、预输入、离地宽容、空中反向、稳定姿态、2.5 px 单元 |
| 工作台与完整关卡 | 18 项通过 | 拖动物体更新/移除碰撞、触摸同时移动跳跃、搭建暂停、光种/检查点/通关、添加删除与重开 |
| 兼容 TD 的端到端发送器 | 5 项通过 | Python SPB2 → 实际 Godot；相同图复用、全图阻塞、断流冻结、恢复 |
| 独立服务端到端 | 6 项通过 | REST GET 与源识别、SPB3 → Godot → 状态回传、REST 修改对象、切换 512 网格、断流恢复 |
| 前端编辑完整回路 | 通过 | Godot 拖动 → HTTP PUT → Python 占据图 → UDP → Godot 碰撞；服务内对象位置同步正确 |

模拟初始地图 166 个合并碰撞矩形，1280×720 逻辑画布 / 512×288 图 = 2.5 px 单元。Python `rasterize()` 与 Godot `make_mask()` 的默认图逐单元完全一致。默认图由 6 个可编辑物体和 2 个固定锚点组成。

输入驱动通关测试的四次中途落点约为 (335.25,512.06)、(556.91,413.98)、(761.04,377.10)、(961.50,333.86)，然后进入出口。三个光种均收集、检查点激活、完成状态成立。路线中额外 respawn=0、relocation=0，未用位置修正伪造过关。

## 实际画面检查

最终视频为 H.264 / 1280×720 / 30 fps / 421 帧 / 14.033 秒。完整 Godot 录制包含搭建拖动、地图变化、游玩、收集和出口。截图与视频来自相同工程和渲染，不是美术概念图。第一轮画面发现边缘过厚/光晕过亮后，收细边缘、降低目标光晕并改善月轮抗锯齿。所有粒子仅影响视觉。

录屏的自动输入由 `tests/demo_driver.gd` 提供：常规 drag/move/jump 调用；不注入角色路线位置，不使用另一套物理。脚本玩家不能代替真人手感测试。

此前验证中发现并修复：HTTP 连接失败时对空响应做 JSON 解析；即将消失的极小粒子触发退化多边形。修复后工作台测试无脚本/绘图错误。软件录屏与实时 HTTP 测试同时运行会导致本环境 CPU 争用，因此最终联调和录制分开执行；没有把离线录制速度当成目标机器的实时帧率。

## 尚未验证

- 真实摄像头、投影仪、屏幕与实体物体的整体光学闭环。
- TouchDesigner 桌面运行、设备选择与 `.toe` 工程；只保留并测试 Python 兼容管线。
- 投影反馈补偿、红外/同步采样；深夜画面仍仅用于模拟/监视。
- Windows/macOS 实机、实际触屏与手柄设备、不同 GPU 的实时性能；触摸事件经过模拟输入测试。
- 真实软阴影、自动曝光变化、镜头畸变、多玩家行为与长时稳定性。

这些项目需要现场验收，不能由本次自动化测试推断通过。
