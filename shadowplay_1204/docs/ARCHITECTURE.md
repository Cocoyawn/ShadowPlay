# ShadowPlay v0.6：外部阴影输入与分层输出

## 职责边界

搭建是玩家在物理世界中移动积木、杆件等障碍物。外部视觉模块负责摄像头采集、标定、阴影提取与二值占据图。游戏不参与正式搭建，也不要求上游识别物体类别。

```mermaid
flowchart TD
    A["现实积木与障碍物"] --> B["屏幕上的物理阴影"]
    B --> C["外部相机与识别模块"]
    C --> D["SPB2 / SPB3 接口"]
    D --> E["地图校验与碰撞"]
    E --> F["角色与游戏状态"]
    F --> G["同一 World2D 的分层渲染"]
    G --> H["监视 / 投影窗口"]
    G --> I["透明 PNG / 黑白遮罩"]
    G --> J["原生纹理扩展接口"]
    K["离线调试模拟器"] --> D
```

本地调试也可直接将占据图交给 `apply_cells`；它和正式接口最终都调用同一碰撞构建器。不会在外部输入上叠加示例地图或保底平台。

## 启动入口

- `main.tscn` / F5：正式模式，等待外部地图。默认不开软件搭建与 HTTP 控制。
- `debug_demo.tscn` / F6，或 `--demo`：模拟物体与手动地图编辑，只用于调试。
- `--debug-tools`：显式开启外部参考后端的调试工具；不属于正式相机接入的必要条件。

离线试玩地图由 `playground_map.gd` 定义，路线覆盖画布两侧和上层。`playground_motion.gd` 只在离线模式启用风车、升降台和带 PinJoint2D 的五球牛顿摆；它们使用真实物理碰撞体，美术归属 terrain 层，mask 层按同一物理姿态绘制白色轮廓，无需逐帧重建占据图。暂停/编辑会停下动态装置，切到外部输入时关闭全部装置碰撞。`atelier_map.gd` 继续作为参考后端的栅格化对照，外部输入的坐标系、目标配置和协议保持独立。

## 独立的输出配置

输入源与美术配置可独立覆盖：默认 `--profile=auto` 随 D 切换选择正式 camera / Demo night；night 展示 background/terrain/player/targets/effects/ui，camera 使用亮底展示 terrain/player/targets/effects/ui；显式 optical 只展示 player/targets 用于投影。显式 `--profile=night|camera|optical` 或 `--view` 不随 D 改变。无论主窗口展示什么，碰撞和玩法只运行一次。识别模块通过 `module/shadow_detector/godot.py` 直接发送当前识别算法生成的二值占据网格，不依赖旧 HTTP 后端。

八层：background=1、terrain=2、player=4、targets=8、effects=16、ui=32、mask=64、debug=128。主节点可见性层覆盖全部位，子节点明确归属。导出 SubViewport 共享同一个 World2D，仅用 canvas_cull_mask 选层，不复制场景或跑两套物理。

## 对接 API

输入：`integrations/shadowplay_sender.py::ShadowMapSender.send(cells,width,height)`。标准库 Python 适配器，不含摄像头算法。接收端和坐标系见 INPUT_INTERFACE.md；字节协议见 PROTOCOL.md。

输出：`main.layers.get_layer_texture(name)`、`release_layer_texture(name)`、`start_export(directory,names,fps,sequence)`、`stop_export()`、`frame_written` 信号。外部 PNG 消费器为 `integrations/read_layers.py`。格式、Alpha 与文件发布规则见 LAYERS.md。

保留 `backend/` 和 `touchdesigner/` 作历史参考/调试生产者；游戏正式运行仅需 Godot。负责视觉模块的队友可完全替换它们。

## 稳定性与光学

输入快照独立，最新合法帧优先；同图复用碰撞；孔洞保留；超过 1800 矩形拒绝；断流 1 秒冻结；新增阴影覆盖角色时寻找安全位置，无安全位置则冻结。当前 UDP 是同机接口，不承诺跨网络大包传输可靠性。

导出仅创建被请求的渲染目标。PNG 编码在单工作线程，GPU 读回在主线程；忙时跳过，不堆积。默认保留最新两组已发布快照，发布清单前先写完同帧全部图层。PNG 解析 pass 将预乘 Alpha 转成标准 straight Alpha；原生纹理仍使用预乘 Alpha。

深色投影影响阴影识别的问题由整体光学方案协调；游戏提供独立背景/玩家/目标/遮罩，让外部模块自主合成。现阶段没有接入 Spout/Syphon/NDI，也未完成真实相机和投影仪现场联调。
