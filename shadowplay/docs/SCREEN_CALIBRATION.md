# 幕面标定方案

玩家看到的阴影和游戏碰撞共享一张 1280×720 逻辑画布。固定平整幕布、相机及投影仪后，通过同一幕面上的对应点，求出相机像素到游戏画布的单应变换。两种方法共用后续透视校正、阴影提取和碰撞栅格化。

| 启动参数 | 方法 | 适用情形 | 保存位置 |
|---|---|---|---|
| `--calibration-method four-corner`（默认） | 四角标定。依次点击实际游戏画面的左上、右上、右下、左下，按 S 保存。 | 手动定位边界、沿用现有设置 | `screen.corners` |
| `--calibration-method checkerboard` | 棋盘标定。全屏投出带编码的黑白棋盘，摄像头识别多个角点并拟合映射。 | 能暂时显示标定图，希望减少人工选点误差 | `screen.checkerboard_corners` |

## 现场操作

在 `shadowplay` 目录运行。独立标定无需启动 Godot。

```sh
uv run --project module python module/calibrate_screen.py --config module/config.json --source 0 --calibration-method checkerboard
```

1. 清空幕面，把说明窗口移到游戏使用的投影显示器，再在该窗口按空格。棋盘自动全屏显示。棋盘的整个 16:9 白色画布应与正式游戏画面边界重合。两者使用相同显示模式、投影机缩放和黑边。
2. 保持设备静止。连续三帧通过检测后窗口关闭，控制台报告末帧拟合误差，归一化幕面四角写入所选配置。Esc 或扫描超时保留上一次标定。
3. 在含有完整 Godot 工程的项目目录启动游戏。识别窗口按 R 可重新执行启动时选定的方法。首次以棋盘模式启动且没有该模式的记录时，会先显示棋盘。两种方法保存独立；棋盘模式启动时采集一份空幕背景。

```sh
uv run --project module python tools/run_camera.py --source 0 --projection --fullscreen --calibration-method checkerboard
uv run --project module python tools/run_camera.py --source 0 --projection --fullscreen --calibration-method four-corner
```

## 棋盘如何映射到游戏坐标

采用 OpenCV 的 ChArUco。程序在 1280×720 白底上居中生成 9×5 方格，最多 32 个内角点。板上的 ArUco 编码给角点确定身份和朝向，相机看到的局部角点可通过 ID 对应到投影画布上的已知像素位置。对于透射幕背面拍摄，也会尝试镜像解码，再换回原相机坐标。[OpenCV 官方棋盘检测教程](https://docs.opencv.org/4.12.0/df/d4a/tutorial_charuco_detection.html)

本项目取至少 12 个角点，要求画布四个外围区域都有观测，再用全部匹配点拟合单应矩阵。验收阈值以游戏逻辑像素计，均方根误差上限为 2.5，单点误差上限为 5。由逆矩阵求出完整画布四角在相机中的位置，接入现有映射器。连续三帧的四角相对首帧移动不超过 2 个相机像素才保存。阈值按默认 5 像素的碰撞格选定，可在现场实验后复核。

## 现场验收

保持投影窗口和游戏窗口覆盖同一区域，投出中心及四个象限的独立十字，比较相机校正后十字中心与预期画布坐标。首轮可取独立测点偏差小于半个默认碰撞格（2.5 游戏像素）为目标。棋盘角点的拟合误差只说明标定图内部的一致性。若独立十字对齐但角色仍踩偏，再用贴幕圆片检查阈值、碰撞栅格和运动延迟。镜头畸变或幕布起伏可造成一个平面单应无法消除的局部误差。
