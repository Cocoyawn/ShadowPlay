# 历史参考后端的调试 API

v0.6 正式相机输入不依赖下列 HTTP 接口。请按 INPUT_INTERFACE.md 使用占据图发送适配器；图层输出见 LAYERS.md。下列接口仅在你显式启动参考后端时适用。

# HTTP 控制接口 v1

服务仅绑定 `127.0.0.1:8787`，所有响应 JSON、`Cache-Control: no-store`。写请求为 JSON 对象，1—65536 B。不接受浏览器 Origin。单机原型接口，无远程认证或跨机器部署支持。建议每帧最多发一份完整物体清单，Godot 已合并尚未提交的编辑。

| 路径 | 方法 | 请求 / 响应 |
|---|---|---|
| `/api/v1/status` | GET | source、grid、session、sequence、revision、processing_ms、camera_ready、error、game_connected、game |
| `/api/v1/scene` | GET | `{objects:[...],revision:1}` |
| `/api/v1/objects` | PUT | `{objects:[...]}`，完整替换清单；仅 mock 可写 |
| `/api/v1/config` | GET / PUT | GET 完整配置；PUT 部分更新，拒绝未知字段 |
| `/api/v1/calibration` | GET / PUT | `{corners:[[0,0],[1,0],[1,1],[0,1]]}` |
| `/api/v1/background` | POST | `{}`；返回 `{captured:true}`，需已有相机帧 |

## 对象

```json
{"objects":[{"id":"bridge","kind":"block","x":340,"y":538,"w":190,"h":28,"rotation":0}]}
```

`id` 唯一，1—64 字符；最多 24 个。kind 为 `block/cone/sphere/hyperboloid/ring`；x/y 是中心，范围 -128..1408 / -72..792；w/h 12..480；rotation 是顺时针角度，-3600..3600。所有数值有限，拒绝 NaN/Infinity。对象可互相重叠，取并集。初始/终点两个小锚点属于模拟图；相机地图不添加隐藏锚点。

## 配置

```json
{"source":"mock","camera":0,"grid":[256,144],"threshold_on":0.34,"threshold_off":0.43,"stable_frames":2,"min_area":3,"calibration_id":1,"fps":20}
```

source 为 mock 或 camera；camera 为 0..32 的设备索引；grid 仅三档 128×72、256×144、512×288；阈值 0.02..0.98 且 on<off；stable_frames 1..12；min_area 1..500 个单元；fps 5..30；calibration_id 1..2³²−1。修改视觉配置会清除旧背景和分割状态，必要时重新采样背景。修改标定 ID 后，Godot 也必须使用对应 `--calibration=ID`。

四角坐标是相机画面中 0—1 的归一化坐标，按 TL/TR/BR/BL，要求凸四边形、面积 ≥ 0.02。返回 200 只意味着配置有效，不能证明实际对齐。摄像头打开是否成功由 status.camera_ready/error 报告。

```bash
curl http://127.0.0.1:8787/api/v1/status
curl -X PUT http://127.0.0.1:8787/api/v1/config -H 'Content-Type: application/json' -d '{"grid":[512,288]}'
curl -X PUT http://127.0.0.1:8787/api/v1/calibration -H 'Content-Type: application/json' -d '{"corners":[[0.08,0.07],[0.94,0.10],[0.92,0.94],[0.06,0.90]]}'
curl -X POST http://127.0.0.1:8787/api/v1/background -H 'Content-Type: application/json' -d '{}'
```

状态码：200 成功；400 参数/JSON/长度错误，旧值保留；403 浏览器 Origin；404 未知路由/方法；409 当前 source 或帧状态不允许操作。错误格式为 `{"error":"..."}`。

`game` 是最近收到的 Godot 回报，不等于此刻状态。必须结合 `game_connected`；超过 1.5 秒没有回报为 false。采集序号与 Godot applied_sequence 可用于排查丢帧，不是端到端时延的直接测量。
