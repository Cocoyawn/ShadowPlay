# 实时阴影边沿识别原型

视觉模块从校正后的相机画面提取实体阴影。单独运行时可输出 JSON 轮廓，使用 `--godot` 时向 Godot 发送 SPB3 二值占据图，供游戏实时生成碰撞地形。支持 `brightness`、`relative`、`edge` 和外部 ONNX 模型 `model` 四种识别模式。Godot 联合启动命令见[项目 README](../README.md)。

## 文件用途

| 文件 | 用途 |
| --- | --- |
| `run_shadow_detector.py` | 主程序：读取摄像头、运行中选识别范围和调双滑条、采集背景、显示结果、发送轮廓 |
| `calibrate_screen.py` | 单独标定识别范围，适合开游戏前先调相机位置 |
| `shadow_detector/geometry.py` | 把摄像头拍到的四边形透视校正为矩形游戏画面 |
| `shadow_detector/camera.py` | 枚举摄像头、优先选择外接设备，供主程序和标定程序共用 |
| `shadow_detector/core.py` | 算法统一入口、亮度与最小宽度阈值、游戏层排除掩码、填洞及轮廓提取 |
| `shadow_detector/model.py` | 可选 ONNX 单通道阴影模型的加载、推理和二值化；不负责训练或转换权重 |
| `shadow_detector/protocol.py` | 将轮廓编码为 JSON 并通过 UDP 发送 |
| `shadow_detector/godot.py` | 将二值掩码重采样为占据网格，按识别模式做网格滤波并发送 SPB3 |
| `shadow_detector/__init__.py` | 对外提供检测器和坐标校正类 |
| `config.example.json` | 默认参数模板；实际设置保存在 `config.json` |
| `pyproject.toml` | uv 项目配置；运行依赖与测试依赖的唯一维护入口 |
| `uv.lock` | uv 锁定的精确依赖版本，供小组成员复现环境 |
| `requirements.txt` | 旧版 pip 安装清单，仅作兼容参考；修改依赖请以 `pyproject.toml` 为准 |
| `tests/` | 无摄像头也可运行的合成画面测试 |

## 版本变更记录

### `module` 到 `module_1104`

下表记录此前相对 GitHub `module/` 旧版的 9 个改动文件。采集尺寸与识别尺寸是两件事：前者由摄像头实际输出决定，后者是四点透视校正后供算法和游戏使用的图像尺寸。

| 文件 | 改动前 | 改动后 | 改动目的 |
| --- | --- | --- | --- |
| `config.example.json` | 模板请求摄像头 `1280×720`，校正后输出 `640×360` | 模板请求 `1920×1080`，校正后输出 `960×540`；`fps: 60` 和亮度等算法参数未改 | 让阴影边界在识别图上占用更多像素，减少低分辨率造成的台阶；`60` 只是请求值，不代表实际帧率。 |
| `shadow_detector/camera.py` | 主程序和标定程序各自写死缺省采集尺寸 | 增加共用的 `DEFAULT_CAMERA_WIDTH = 1920`、`DEFAULT_CAMERA_HEIGHT = 1080` | 避免两个入口使用不同的缺省尺寸；外接摄像头优先的选择逻辑未改。 |
| `shadow_detector/geometry.py` | 没有统一的缺省校正输出尺寸 | 增加 `DEFAULT_OUTPUT_SIZE = (960, 540)` | 供主程序和选角验证共用；四点透视变换算法未改。 |
| `calibrate_screen.py` | 缺省请求 `1280×720`，不显示摄像头真正返回的尺寸 | 使用共用缺省值；选角前读取一帧，打印实际尺寸和请求尺寸，实际尺寸不足时提示 | 现场确认摄像头有没有达到请求分辨率，避免把插值放大误当成真实细节；选角操作未改。 |
| `run_shadow_detector.py` | 缺省使用旧尺寸；不报告实际采集尺寸；只要背景文件存在就直接加载 | 使用共用缺省值并打印实际采集尺寸；旧背景图与新输出尺寸不同时自动重新采集；选角验证使用共用输出尺寸 | 避免分辨率升级后沿用尺寸不匹配的旧背景，并方便定位摄像头模式问题；仍须先通过 `PerspectiveMapper.apply` 才会做梯形校正。 |
| `shadow_detector/core.py` | 所有模式都直接模糊二值掩码，再以 `127` 重新二值化 | `brightness` 模式计算阴影内外到边界的有符号距离、平滑距离图，再按零点重建边界；其他模式沿用原方法 | 减少几像素尺度的边界锯齿，尽量保持大块阴影内部；亮度判定及 `boundary_blur_kernel` 默认值 `5` 未改。不能修复大片误检、错误粘连或明显漏检。 |
| `tests/test_geometry.py` | 未检查新尺寸是否在模板、常量和输出图之间一致 | 增加 `1920×1080` 请求与 `960×540` 输出的合成测试 | 防止以后只改其中一处尺寸。 |
| `tests/test_shadow_detector.py` | 未覆盖新边界平滑方法 | 增加小台阶平滑、游戏层排除孔洞仍保留的合成测试 | 检查平滑确实改善小锯齿，且不会填回角色或金币的排除区；合成测试不等于现场效果验证。 |
| `README.md` | 说明及示例仍按旧分辨率、旧平滑方法 | 更新运行步骤、掩码尺寸、校正接入要求、实测帧率和本节说明 | 让组员按当前代码配置并理解效果边界。 |

本地 `config.json` 含现场设备、四角和阈值设置，`background.png` 是现场采集结果；二者不属于上述 9 个公共文件。仅更新模板不会覆盖组员已有的 `config.json`。改变输出尺寸后，游戏层传给 `detect` 的排除掩码也必须改为相同高宽，默认数组形状为 `(540, 960)`。

### `module_1104` 到 `module_1121`

`module_1121` 是可独立运行的完整模块，包含上表所述代码，也包含下面 5 个相对 `module_1104` 的改动文件；其余源码、依赖和测试文件一并复制，以免运行时缺文件。`calibrate_screen.py` 复用主程序的 `select_region`，因此也会获得新的选角操作，无需单独修改。

| 文件 | 本次改动 | 目的 |
| --- | --- | --- |
| `run_shadow_detector.py` | 选角画面进入时冻结；`Space` 重新取景；增加可点击放大镜和 4×、8×、16× 倍数切换；方向键以相机像素微调最后一个角；重新标定后丢弃一帧缓冲画面 | 让四角更容易落在真实投影边界上，尤其在 1920 宽相机画面缩小预览时。 |
| `shadow_detector/core.py` | 背景图改用字节缓冲解码和编码读写 | 兼容包含中文字符的 Windows 项目路径，避免背景图读写失败。 |
| `tests/test_region_editor.py` | 增加冻结时只取一帧、放大镜内精确选像素、放大镜与普通预览点击坐标换算的测试 | 检查新选角行为。 |
| `tests/test_shadow_detector.py` | 增加中文路径下背景图保存与重新读取的测试 | 检查路径兼容修复。 |
| `README.md` | 补充选角按键、放大镜操作和本次变更说明 | 便于组员按新版本操作。 |

方向键微调和放大倍数的实际手感仍须在现场键盘上确认。本次不上传现场 `config.json`、`background.png`，也不上传 `.venv`、`__pycache__` 或测试缓存。

## 安装

以下模块命令从 `shadowplay-godot/module` 目录运行。建议使用 Python 3.12。首次在 Windows 上安装 uv 后重新打开 PowerShell，再安装模块依赖。

```powershell
winget install --id astral-sh.uv -e
uv sync --locked --python 3.12
if (!(Test-Path config.json)) { Copy-Item config.example.json config.json }
```

`uv run` 使用项目虚拟环境。现场参数和已保存的标定角点以现有 `config.json` 为准。

## 第一次运行

1. 固定外接摄像头和投影仪，尽量不要让摄像头自动改变曝光。插好摄像头后运行 `uv run python run_shadow_detector.py --list-cameras`，确认显示的名称和编号。默认请求摄像头输出 `1920×1080`；启动日志会显示**实际**采集尺寸，若硬件只返回更低分辨率，增大识别画面只是在插值放大。
2. 运行 `uv run python calibrate_screen.py` 设定有效识别范围。摄像头斜拍、投影呈梯形时也按画面的四角选取。
3. 依次点击识别范围的左上、右上、右下、左下四个角，按 `S` 保存；绿色线是旧范围，黄色线是新范围。
4. 保持投影区域无人、无物体遮挡，运行 `uv run python run_shadow_detector.py --recalibrate`。从旧版 `640×360` 切换到新版分辨率时也要重新采集背景；程序发现旧背景尺寸不符会自动重采。
5. 程序等待两秒后采集 25 帧背景，随后开始识别。
6. 在 `Shadow controls` 窗口拖动 `Brightness below` 与 `Min width px` 滑条，边看 `Shadow mask` 边调节。滑条仅影响本次运行；要固定初始值，请修改 `config.json`。

以后可直接运行：

```powershell
uv run python run_shadow_detector.py
```

按键：

- `R`：运行中重新选择识别范围；保存后自动重新采集背景，期间暂停轮廓输出
- `C`：重新采集干净背景
- `Q` 或 `Esc`：退出
- `Shadow controls` 的 `Brightness below`：亮度阈值 `0—255`；仅 `brightness` 模式生效，数值越高，识别的暗区域越多。
- `Shadow controls` 的 `Min width px`：最小阴影宽度，单位是**透视校正后的画面像素**；`0` 表示关闭这一步额外过滤（原有 `open_kernel` 仍生效），数值越高越容易去除细绳，也可能抹掉细小积木影子。对所有算法生效。
- 黄色线：供物理引擎使用的简化轮廓
- 绿色区域：识别出的阴影

选择范围的窗口中：左键按顺序选四角；`S` 保存；`R` 清空本次选点；`Backspace` 撤销一个点；`F` 选择整个相机画面；`Esc` 取消并保留旧范围。保存后手和物体应移开幕布，程序等待两秒，再采集 25 帧新背景。四点需围成一个不交叉的凸四边形。

选点窗口为了点得准做了两件事。一是**画面冻结**：进入窗口时只取一帧，之后画面不动，循环只重画准星和放大镜，所以它们能跟着鼠标走而不是跟着摄像头刷新；选点过程中若要重新取景，按 `Space` 再抓一帧。二是**可点击放大镜**：光标对侧的角落有一块 200×200 的放大面板，显示光标所在位置的相机原始像素（最近邻放大，不做插值，避免伪造出画面里没有的边界灰度），`+`/`-` 在 4×、8×、16× 之间切换。**在放大镜内点击**会把选点落在那一个相机像素上；在放大镜外点击按预览比例换算——1920 宽采集时预览是 0.5 倍，最小步长是 2 个相机像素，所以需要 1 像素精度时把光标移进放大镜（进入后面板内容会停住，移动光标即在这块图里挑像素）。选好点后还可用方向键以 1 个相机像素为单位微调最后一个点。这些操作都只影响选点精度，不改变保存格式。

### 命令和参数

```powershell
uv run python run_shadow_detector.py --config config.json --source 0 --background background.png
uv run python run_shadow_detector.py --source ../demo.mp4 --no-udp --recalibrate
uv run python calibrate_screen.py --config config.json --source 1
uv run python run_shadow_detector.py --list-cameras
uv run python calibrate_screen.py --list-cameras
uv run python run_shadow_detector.py --algorithm brightness
uv run python run_shadow_detector.py --algorithm brightness --brightness-threshold 120 --min-width 9
uv run python run_shadow_detector.py --algorithm relative
uv run python run_shadow_detector.py --algorithm edge
uv run python run_shadow_detector.py --algorithm model --model-path models/shadow.onnx
uv run python -m pytest -q --basetemp .pytest_cache/uv-tmp
```

`run_shadow_detector.py` 参数：

- `--config`：JSON 配置路径，默认 `config.json`；首次没有该文件时读取 `config.example.json`，运行中保存范围会新建 `config.json`。
- `--source`：`auto`、摄像头编号（如 `0`、`1`）、设备名称或视频路径；默认取配置里的 `camera.source`，其默认值为 `auto`。手动指定可覆盖自动选择。
- `--list-cameras`：列出 DirectShow 摄像头编号、名称和分类，然后退出，不打开摄像头。
- `--background`：空场背景图片路径，默认 `background.png`。
- `--recalibrate`：忽略旧背景，启动时重新采集；手动修改四角后必须使用。
- `--no-udp` 关闭 JSON 轮廓发布，适用于单独预览。
- `--godot` 改用 SPB3 发送占据图，独立于 JSON 轮廓开关。`--grid` 可选 128、256、512，默认为 256。`--godot-port` 默认为 7001，`--calibration-id` 默认为 1。
- `--algorithm brightness|relative|edge|model`：选择分割方法；覆盖 `config.json` 中的 `detector.algorithm`，默认 `brightness`。
- `--brightness-threshold 0..255`：设置亮度滑条的初值，默认取配置的 `brightness_threshold`（模板为 `120`）。仅 `brightness` 模式用于分割。
- `--min-width 非负整数`：设置最小宽度滑条的初值，默认取配置的 `minimum_width_px`（模板为 `0`，即关闭）。
- `--model-path 路径`：仅用于 `model` 模式，指定**已准备好的兼容 ONNX 阴影分割模型**；覆盖 `detector.model_path`。没有模型文件会明确报错，不会自动下载或退回亮度模式。

### 识别算法

| 模式 | 判断方法 | 适用与限制 |
| --- | --- | --- |
| `brightness` | 灰度值低于 `brightness_threshold` 的像素作为阴影，再做形态学处理 | 当前模式。亮度滑条控制分割阈值，空间边界平滑可按配置开启。投影画面中的暗色素材可能被识别为阴影。 |
| `relative` | 旧版方法：与空场背景比较亮度下降和颜色变化，再填洞、平滑 | 为兼容此前的现场配置而保留；亮度滑条对它无效，仍可在配置中调整 `relative_drop` 等参数。 |
| `edge` | 对“背景亮度减去当前亮度”的图像做 Canny 边缘检测，连接边界，只填充内部有足够暗像素的封闭区域 | 可比较轮廓质量；边界不闭合、阴影太淡时可能漏检。仍用背景差确认阴影，不会把任意亮边缘都当地图。 |
| `model` | 外部模型逐像素输出阴影分数，二值化后走相同的填洞、轮廓和 UDP 流程 | 对照实验接口；需要兼容的真实阴影权重，运行速度与效果必须现场测量。 |

`brightness`、`relative` 和 `edge` 对像素做时序滤波。使用 `--godot` 时，占据网格再做一次时序滤波。`model` 直接使用当前帧的掩码和网格。模型的分数阈值、单帧形态学处理、最小面积过滤和 SPB3 发送频率仍然生效。

模型接口目前接受单输入、单通道输出的 ONNX 文件，输入为 RGB、数值范围 `0—1`、张量形状 `1×3×H×W`；输出形状须为 `H×W`、`1×H×W` 或 `1×1×H×W`，每像素表示阴影概率或 logit。配置中的 `model_input_width`/`model_input_height` 默认 256；`model_output_kind` 为 `probability` 或 `logit`；`model_shadow_threshold` 默认 0.5。输入输出规格不匹配的模型不能直接使用。当前不包含可运行的模型权重，也未声称模型模式经过摄像头实测。

[FSDNet 作者仓库](https://github.com/xw-hu/FSDNet)和[研究汇总的权重列表](https://github.com/xw-hu/Unveiling-Deep-Shadows#weights-and-code)提供现成阴影检测模型及权重，但其原始 PyTorch `.pth` 权重**不能直接传给** `--model-path`；原实现还依赖旧版 PyTorch/CuPy。要接入需先使用匹配的网络结构与预处理方法导出兼容 ONNX，并验证输出含义。项目没有附带或验证这一转换流程，因此不建议把模型模式当作现场演示的唯一识别方案。

### 配置平滑与响应速度

| 参数 | 当前 `config.json` | 作用 |
| --- | --- | --- |
| `detector.boundary_blur_kernel` | `1` | 关闭空间边界平滑。设为 `5` 时，亮度模式使用距离场平滑，其他模式平滑二值图。 |
| `detector.temporal_alpha` / `temporal_threshold` | `0.55` / `0.48` | 识别图上的逐像素时序滤波。`model` 跳过此步骤。 |
| `output.godot_grid_temporal_alpha` / `godot_grid_temporal_threshold` | `0.45` / `0.5` | 发给 Godot 的网格时序滤波。`model` 将 alpha 设为 `1.0`，直接使用当前网格。 |

`alpha` 越小，历史帧权重越大。修改配置后重启识别器。空间平滑和时序滤波是两个独立设置，`boundary_blur_kernel=1` 只关闭前者。配置模板仍采用 `boundary_blur_kernel=5`。

`brightness_threshold` 与 `minimum_width_px` 是两个滑条的初值。最小宽度用形态学开运算近似去除细结构。`edge_low` 和 `edge_high` 控制 Canny 双阈值，`edge_close_kernel` 控制边界连接，`edge_min_dark_fraction` 指定封闭区域的最低暗像素比例。`relative_drop`、`maximum_chroma_distance` 和 `use_adaptive_threshold` 主要用于 `relative` 模式，`minimum_drop` 也用于 `edge`。调整滑条会清除像素级滤波中累积的旧状态。

`calibrate_screen.py` 参数：`--config` 指定写入的配置路径（默认 `config.json`）；`--source` 与主程序相同，默认自动优先外接；`--list-cameras` 只列设备。保存标定后，单独启动主程序时应加 `--recalibrate`。

### 摄像头自动选择

Windows 上使用 DirectShow 枚举设备，先尝试名称可判定为外接的摄像头，再尝试名称未分类的摄像头；只有没有这两类设备时才使用识别为内置的摄像头。未分类的多个设备会先尝试较高编号，但编号不是可靠的内外接标识。启动时会打印实际使用的名称与编号。外接摄像头已连接却打不开时会报错，不会偷偷改用内置摄像头。虚拟摄像头不会参与自动选择，但可以用 `--source` 明确指定。

在 `config.json` 的 `camera` 段中：`source` 默认为 `"auto"`；`preferred_name` 可填写外接摄像头名称的一部分，例如 `"Logitech"`；`internal_name_keywords` 可补充内置摄像头名称中的词。名称分类依赖驱动提供的名称，无法保证所有厂家都标注准确；若自动选择结果不符合现场设备，先用 `--list-cameras` 查看名称，再使用 `--source 设备编号` 或设置 `camera.preferred_name`。旧配置中的 `camera.index` 已由 `camera.source` 取代；没有 `source` 时也会使用自动选择。新插入或拔出摄像头后重新启动程序以重新枚举。

当前 `config.json` 的 `camera.preferred_name` 为空。若始终使用同一台外接摄像头，可填入其名称，或启动时传入 `--source` 指定设备。已有现场配置可继续使用。
列设备和启动日志会将匹配该名称的设备显示为 `[preferred]`（首选）。这是项目选择标记，并非 Windows 提供的设备类型。

`config.json` 中与范围相关的参数：`screen.corners` 是四角的归一化相机坐标，运行中按 `R` 会自动更新；`screen.output_width` / `screen.output_height` 是校正后识别画面的像素大小，默认 `960×540`。`camera.width` / `camera.height` 默认请求 `1920×1080`，但实际尺寸由摄像头驱动决定，程序启动时会报告。提高输出分辨率会增加逐帧计算量；仅放大低分辨率输入不会增加真实细节。改变输出大小后程序会检查旧背景尺寸并重新采集；改变四角后也需重新采集背景。改变摄像头采集分辨率可能改变视角或裁切范围，应重新核对四角标定。`output.mirror` 为真时，选角窗口和检测都使用镜像后的相机画面。

四点校正解决的是**摄像头输入画面与游戏碰撞坐标的对齐**。投影仪本身若把游戏画面投成梯形，还需在投影仪或游戏渲染端做输出校正。

使用视频文件离线调试：

```powershell
uv run python run_shadow_detector.py --source ../demo.mp4 --no-udp --recalibrate
```

## 给游戏和物理引擎的接口

Godot 从 `run_shadow_detector.py --godot` 接收 [SPB3 占据图](../docs/PROTOCOL.md)。`Shadow mask` 窗口显示识别二值图，Godot 使用面积重采样后的网格。

程序默认将 JSON 通过 UDP 发往 `127.0.0.1:8765`。坐标已经归一化到 `0.0—1.0`，不依赖摄像头分辨率。每一帧示例：

```json
{
  "type": "shadow_contours",
  "version": 1,
  "sequence": 42,
  "timestamp": 1791950000.12,
  "frame_size": [960, 540],
  "objects": [
    {
      "polygon": [[0.12, 0.43], [0.55, 0.45], [0.51, 0.62]],
      "center": [0.39, 0.51],
      "area": 0.084,
      "bbox": [0.12, 0.43, 0.43, 0.19]
    }
  ]
}
```

物理引擎端每帧删除旧的阴影碰撞体，再根据 `polygon` 创建静态多边形碰撞体；如果对象带有下文的 `holes`，还须扣除内部洞。为了避免抖动，建议游戏端再对相邻两帧顶点做插值，或将碰撞体更新频率限制在 30 Hz。

### 游戏层排除掩码接口

游戏端每帧可提供一张二维掩码给 `ShadowDetector.detect(rectified_frame, exclude_mask=game_mask)`。掩码须与**透视校正后的识别画面**等宽高（默认宽 `960`、高 `540`，数组形状为 `(540, 960)`），而不是摄像头原始分辨率；`0` 表示允许识别阴影，**非零**表示游戏方块、金币等投影元素，禁止识别为阴影。可以传 `np.uint8` 的 `0/255` 图，也可以传布尔数组。每帧传入新的掩码即可跟随游戏物体移动；省略参数则不排除任何区域。目前主程序没有假设游戏引擎的传输协议，游戏组在联调时把它接到每帧调用处即可。

```python
rectified_frame = mapper.apply(camera_frame)
game_mask = make_game_layer_mask()  # 与 rectified_frame 高宽相同；角色/金币像素为 255
observation = detector.detect(rectified_frame, exclude_mask=game_mask)
```

若队友绕过 `PerspectiveMapper.apply`、直接把摄像头原始帧传给 `detect`，四角透视校正不会自动发生；应先加载同一份 `screen.corners` 和输出尺寸并完成映射，再检测。调整分辨率不会替代这一步。摄像头或幕布位置改变后需要重新标定。

排除会在时间滤波后再次生效，不会因为填洞或平滑而把游戏物体重新识别进二值图。若游戏掩码完全位于一块大阴影内部，UDP 对象会额外带可选字段 `"holes"`：每个元素是一个归一化坐标的洞轮廓，与 `polygon` 使用相同坐标系。物理引擎创建碰撞体时须从外轮廓中扣除这些洞；若游戏端只使用 `polygon` 而忽略 `holes`，内部排除区仍可能发生碰撞。无内部洞时不发送该字段。

## 参数调整顺序

实际场地中先只调整以下几项：

1. `brightness` 模式漏检：把 `Brightness below` 滑条向右调；误检太多则向左调。游戏角色/金币应通过排除掩码处理，不宜一味降低阈值。
2. 细绳误识别：增大 `Min width px`，直到绳子消失但摆球仍保留；改变识别画面分辨率后要重新调此像素值。
3. `relative` 模式漏检：降低 `relative_drop`（例如 `0.20` 改为 `0.14`）；误检投影色块时提高 `minimum_drop` 或降低 `maximum_chroma_distance`。
4. 边沿破碎或存在小缺口：增大 `close_kernel`（建议 7—15）；值太大会把相邻阴影粘在一起。
5. 内部亮斑：保持 `fill_holes: true`；这会填补完全封闭的孔洞，但游戏排除掩码会在其后重新扣除。
6. 边缘锯齿：先核对启动日志中的实际采集分辨率和 `screen.output_width` / `screen.output_height`；如果原始幕布区域本身像素不足，单纯放大输出不能恢复细节。当前已关闭边界平滑，可将 `boundary_blur_kernel` 从 `1` 改为 `5` 对比距离场平滑的效果与耗时。若出现大尖角、大片错误连接或内部漏检，应检查亮度阈值、投影区域和原始掩码，不能靠边界平滑解决。
7. 小噪点太多：增大 `minimum_area` 或 `open_kernel`。
8. 画面闪烁时可降低 `detector.temporal_alpha`。如果识别预览稳定而碰撞格抖动，可单独降低 `output.godot_grid_temporal_alpha`。响应太慢时可提高对应的 alpha。两项设置用于非模型模式。复杂背景可试验 `relative` 模式和 `use_adaptive_threshold`，但后者可能增加误检。

## 现场布置建议

- 摄像头与投影仪必须固定，移动任一设备后重新做四点标定并按 `C` 采背景。
- 关闭摄像头的自动曝光、自动白平衡、低照度增强；这些功能会让整个画面亮度漂移。
- 相机尽量靠近投影仪光轴，以减小玩家身体挡住摄像头以及阴影位置偏差。
- 游戏背景尽量使用高亮、低纹理配色，真正的游戏物体用高饱和颜色，便于色彩一致性筛选排除它们。
- 现场灯光变化后，清空幕面并按 `C` 重采空场背景。
- 当前配置请求 1920×1080、60 FPS，以 960×540 做识别。可独立调整摄像头采集和识别画布尺寸。调整采集尺寸后重新核对四角，对齐后重采背景。

## 帧率与延迟

识别窗口的 FPS 统计整个处理循环。摄像头请求值写在 `camera.fps`，实际读帧帧率需单独测量。SPB3 上限为 20 Hz，且只在识别循环里检查发送间隔。网格时序滤波还可能使变化到下一次发布才生效。Godot 回包的 `mesh_ms` 用于查看地形更新耗时。

Windows 本机合成帧测得，960×540 识别在开启边界平滑时约 32 ms，关闭后约 17.5 ms。保留平滑并改为 640×360 时约 15 ms。这些是识别阶段的中位数，摄像头和投影端到端延迟需现场测量。详见[分段计时](../docs/VALIDATION.md)。

## 模型模式与现场使用

你们的目标是把积木、手等物体**投下的阴影**变成碰撞地图，不需要识别投影物体的类别。通用的人/物体语义分割权重不能代替阴影检测权重。先在现场用 `brightness`、`relative` 和 `edge` 模式对比准确率与帧率，再决定是否值得适配 FSDNet 等现成阴影模型。游戏方块、金币的排除掩码接口已经提供，但具体从游戏引擎向检测进程传输掩码的方式须由联调双方约定。

