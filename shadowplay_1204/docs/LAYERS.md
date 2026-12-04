# 图层与输出接口 v0.6

所有图层共享一个 World2D 和一套游戏状态/物理，不复制角色或重跑物理。主窗口和各导出 SubViewport 分别使用可见性掩码；隐藏地形渲染不会删除地形碰撞。图层不是后处理从合成图抠出来的。

| 名称 | 掩码 | 内容 |
|---|---:|---|
| background | 1 | 不透明夜景 |
| terrain | 2 | 透明背景的地形美术 |
| player | 4 | 角色本体；不含拖尾和外部光晕 |
| targets | 8 | 光种、出口与目标标记 |
| effects | 16 | 主角光晕、拖尾、跳跃环、收集与完成特效 |
| ui | 32 | 图标与调试编辑界面 |
| mask | 64 | 纯黑白实际碰撞占据图，不透明 |
| debug | 128 | 技术诊断/标定标记；用 F3/C 开启内容 |

默认 `--profile=auto`：正式模式使用 camera / mask=62（地形、玩家、目标、效果、UI）与亮底，Demo 使用 night / mask=63。D 切换时自动采用对应显示配置。显式 `--profile=night|camera|optical` 或 `--view=...` 固定显示设置，不随输入模式切换。显式 optical / mask=12 仅显示玩家和目标，适合真实投影。导出层不受主窗口 mask 影响。F1 隐藏 UI 内容时，导出的 UI 也为空；blank/calibration 等游戏状态会影响正常绘制。mask 层始终反映当前实际保留的碰撞地图。

## 连续文件输出

```bash
godot --path godot -- --export-layers=player,terrain,mask --export-dir="/absolute/output" --export-fps=15
```

导出采用固定 1280×720、PNG、原点左上。player/terrain/targets/effects/ui/debug 带 Alpha，可独立合成；background 不透明，mask 只有不透明黑白像素。导出前通过独立解析 pass 把 Viewport 的预乘 Alpha 转为标准 straight Alpha；用 PNG 的 Alpha 合成，不要再手动把 RGB 乘一次 Alpha。mask 是数据层，应以最近邻方式读取，不要用它替代柔化后的美术地形。

每次启动导出创建独立 run 目录，避免清理已有文件。每个快照各层来自同一渲染帧：

```
run_.../
  latest.json
  frame_00000023/player.png
  frame_00000023/terrain.png
  frame_00000023/mask.png
```

先在新帧目录写完全部 PNG，然后原子重命名发布 latest.json。消费端应先读取一次清单，再按其中路径读图，不要分别寻找各层“最新文件”。`integrations/read_layers.py` 提供可复制的读取器，慢消费者遇到旧帧被清理时会重读最新清单。

```json
{
  "version": 1,
  "alpha_mode": "straight",
  "frame_id": 23,
  "timestamp_ms": 1200,
  "width": 1280,
  "height": 720,
  "source": "EXTERNAL",
  "source_sequence": 48,
  "stale": false,
  "grid": [256,144],
  "target_fps": 15,
  "skipped": 0,
  "layers": {
    "player": "frame_00000023/player.png",
    "terrain": "frame_00000023/terrain.png",
    "mask": "frame_00000023/mask.png"
  }
}
```

默认清理自己生成的旧帧，只留最新两组已发布快照；写入过程中可能多一组。`--export-sequence` 则保留全部，适合录制和离线后期，磁盘用量持续增加。F4 停止会等待正在写入的那组完成；再次开始创建新 run 目录。

PNG 编码与写盘放在一个工作线程；GPU 读回仍发生在主线程，所以不是零开销。只渲染请求输出的层；写线程忙时跳过快照，不建立无限队列。`target_fps` 是上限目标，不保证实际帧率。请按设备性能减少层数或降低帧率。`--headless` 没有图形输出，本功能会明确报错。

## 游戏内扩展 API

```gdscript
# main.layers 是 LayerOutput 实例。
var texture: ViewportTexture = main.layers.get_layer_texture("player")
# 消费 texture.get_rid() 的原生适配器需自行处理 GPU 同步与生命周期。
main.layers.release_layer_texture("player")

var names: Array[String] = ["player", "targets", "mask"]
main.layers.start_export("/absolute/output", names, 15, false)
main.layers.stop_export()
main.layers.frame_written.connect(on_frame_written)
```

`get_layer_texture()` 让这一层持续更新，并返回同一游戏世界中的独立纹理，供后续原生输出模块接入。原生 ViewportTexture 保留 Godot 的预乘 Alpha，接原生适配器时要按 premultiplied Alpha 处理；只有 PNG 输出做 straight Alpha 转换。它没有自动实现 Spout、Syphon、NDI 或网络视频编码。当前外部可直接使用的是连续 PNG+JSON；有更高实时性要求时，在此接口上接原生纹理传输，保持游戏层不变。

参考实现依据 Godot 4.5 的 CanvasItem visibility_layer、Viewport canvas_cull_mask、共享 World2D 和 SubViewport：
https://docs.godotengine.org/en/4.5/classes/class_canvasitem.html
https://docs.godotengine.org/en/4.5/classes/class_subviewport.html
https://docs.godotengine.org/en/4.5/classes/class_viewport.html
