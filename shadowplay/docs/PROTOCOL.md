# SPB2 / SPB3 占据图协议

同机 UDP，默认接收 `127.0.0.1:7001`。每个包是完整二值图。头部 32 B、小端，负载按行从左上到右下，MSB-first，1=实心。无压缩，无轮廓凸包。

| 偏移 | 类型 | 字段 |
|---|---|---|
| 0 | char[4] | SPB2 或 SPB3 |
| 4 | u8 | version 2 或 3，必须与 magic 匹配 |
| 5 | u8 | flags，当前必须 0 |
| 6 | u16 | header_size=32 |
| 8 | u32 | 随机 session |
| 12 | u32 | 单调递增 sequence |
| 16 | u32 | 生产者单调时钟 capture_ms，低 32 位 |
| 20 | u16 | width |
| 22 | u16 | height |
| 24 | u32 | calibration_id |
| 28 | u32 | payload_size=width×height/8 |
| 32 | bytes | 位图 |

Python struct：`<4sBBHIIIHHII`。

| 协议 | 尺寸 | 包大小 | 世界单元 |
|---|---|---|---|
| SPB2 | 128×72 | 1184 B | 10 px |
| SPB3 | 128×72 | 1184 B | 10 px |
| SPB3 | 256×144 | 4640 B | 5 px |
| SPB3 | 512×288 | 18464 B | 2.5 px |

SPB3 不放宽长度校验。大包用于 loopback；不宣称经过以太网/Wi-Fi 时无需 IP 分片。一个包丢失，下一完整快照即可恢复，无增量同步链。

原点左上，逻辑世界 1280×720。后端每 20 Hz 推送，接收端队列只保留最新合法图，物理帧内应用。相同图不重复构建碰撞。

接收端拒绝倒序/重复包。新 session 仅在旧会话超过 1 秒静默或 U 解锁后接受。sequence 达到 u32 上限前生产者应换 session；当前样例不会长达数年持续运行来覆盖此边界。calibration_id 不匹配拒绝，不自动缩放或猜测。

Godot 每 100 ms 向已接受生产者的源端口回 JSON：session、received_sequence、applied_sequence、stale、grid、rectangles、mesh_updates、mesh_ms、error、cube、rotation、grounded、blocked、frozen、respawns、relocations、jumps_used、jump_count、building、collected、completed、source、editable、night。后端验证回报来源地址及 session，HTTP status 内呈现最近一份。
