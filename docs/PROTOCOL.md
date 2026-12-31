# 协议与实现原理说明（已脱敏）

本文记录 SC50 通过云端中继输出到电脑摄像头的工作原理。文中所有 `crypt`、`access_token`、`oid` 等参数值均为占位符，不包含任何真实用户凭证或设备标识。

## 1. 硬件与局域网边界

- SC50 的 Type-C 接口仅用于供电（5V / 1.5A），不支持 USB UVC 视频输出。
- 局域网内未发现开放的 RTSP / ONVIF 服务。官方 App 的云端转发模式为 `reqtype=3`。
- 接口参数示例（注意 `encryptmode=0`、`encryptmethod=0` 表示 RTP 视频载荷本身未做二次加密，加密主要在传输层 TLS 上）：

```
https://ossx-link.ztehome.com.cn:5443/api/appgw/v1/api/v3/get-stream-token
  ?oid=<设备OID>&quality=0&reqtype=3&encryptmode=0&isGcmEncrypt=0&serviceType=...&phoneid=<手机ID>
  &uid=<UID>&locale=...&clientid=<CLIENT_ID>&access_token=<ACCESS_TOKEN>&streamType=...
```

- 请求头需带 `User-Agent: okhttp/4.12.0`。该接口参数中无时间戳签名，`access_token` 有效时替换对应参数即可请求。
- 接口返回 JSON：外层 `status == "ok"` 且 `result.code == 0` 且 `result.reqserver` 非空即为成功。`reqserver` 是形如 `rtsp://<中继域名>:8000/...?...crypt=<64位鉴权串>&life=300...` 的地址，拼上 `type=0` 后作为 RTSP 地址使用。
- Python 默认 HTTPS 证书校验对该接口证书链可能报验证失败，代码使用 `ssl._create_unverified_context()` 请求。

## 2. `quality` 清晰度参数实测

针对同一台 SC50 在 `reqtype=3` 云端中继下实测：

| `quality` | 视频编码与实际分辨率 | 帧率 |
|---|---|---|
| `0`（默认主码流） | H.265 (HEVC)，**2880×1620** | 20 fps |
| `2` / `4` | H.265 (HEVC)，**2880×1620** | 20 fps |
| `1` / `3` | H.265 (HEVC)，848×480（低清子码流） | 20 fps |

本项目 `token_provider.query_token_api()` 默认将 `quality` 固定为 `0`（可通过环境变量 `SC50_QUALITY` 修改），确保拿到 3K 主码流而不是低清子码流。

## 3. RTSP over TLS 与本地中转（`rtsp_relay.py`）

- 云端 `8000` 端口要求 **RTSP over TLS**（直接发明文 OPTIONS 会被立即 RST 断开）。
- 但直接用 OpenCV 的 `rtsps://` 或 FFmpeg 的 `rtsps:// -tls_verify 0` 直连仍会遇到两个坑：
  1. Windows SChannel 证书链报错（`0x80090325`）；
  2. 上游服务器部分响应（如 OPTIONS）返回的 `CSeq` 与请求不一致，导致客户端报 400 或拒绝继续。
- 因此本地起 `rtsp://127.0.0.1:18554/sc50` 中转：
  - `DESCRIBE` / `SETUP` / `PLAY` 透传给上游 TLS 连接，并记录客户端最新 `CSeq`；
  - 上游响应里的 `CSeq` 统一重写回客户端上次的 `CSeq`；
  - `Content-Base` 与 SDP 内的 `a=control:trackID=x` 重写为本地地址，使客户端后续 `SETUP trackID=1` 正确映射回上游 `.../trackID=1`；
  - `OPTIONS` 和 `PAUSE` 由本地直接代答 200 OK，绕开上游 CSeq 异常；
  - RTP/RTCP interleaved 帧（`0x24 '$'` 头 + 2 字节大端长度）原样透传；
  - 每次有客户端连入本地中转时，都重新调 `get-stream-token` 获取新鲜的 `reqserver`（避开 `life=300` 过期），上游空闲超过 25 秒自动关闭套接字并释放连接。

## 4. 低延迟推流与防卡死（`sc50_webcam.py`）

### 为什么不能直接用 FFmpeg 默认参数 + FIFO 管道慢读

1. **默认探测缓冲**：FFmpeg 默认的 `probesize`（5MB）/`analyzeduration` 会为了探测格式先缓冲一段码流；在约 0.8Mbps 的低码率下，几 MB 的积压就是几十秒画面。而且管道是 FIFO（先进先出），消费端一旦按固定 20fps 慢慢读且从不丢旧帧，初始积压就会**永久变成固定延迟**。
2. **生产快于消费的滚雪球**：若主程序读取管道后调用 `sleep_until_next_frame()` 限制在严格 20.0fps，而上游/解码输出瞬时速度略高（或稍有抖动），多出的帧会不断堆在 FFmpeg 内部队列和管道里，延迟从几秒一路涨到几十秒（实测曾出现约 45 秒延迟）。
3. **阻塞冻结虚拟摄像头**：如果拉流、读管道、喂虚拟摄像头都在同一个主循环里，一旦上游断流或重连，Python 阻塞在管道读取上，`pyvirtualcam.send()` 停止调用，虚拟摄像头就冻结在最后一帧。

### 本项目的解决办法

- **FFmpeg 参数低延迟化**：`-probesize 32 -analyzeduration 0 -fflags nobuffer -flags low_delay -avioflags direct -max_delay 0 -reorder_queue_size 0`，输出端用 `-fps_mode passthrough`（不启用 `-r` CFR 补帧队列），并按原始帧大小 `probesize` 快速解出第一帧。注意不使用部分精简版 FFmpeg 不支持的 `-rw_timeout` 参数。
- **后台线程高速排空管道**：用 `BufferedReader.read(frame_bytes)`（C 层一次读满 14MB，不做 Python 循环拼接）连续读取每一帧，转零拷贝 numpy 视图后立即**覆盖写入单槽变量** `state["arr"]`。即使中途堆积了 10 帧旧画面，后台线程也会在几毫秒内读完并只保留最后一帧，旧帧自然丢弃。
- **独立推流主循环**：主线程始终以目标 fps 调用 `cam.send(最新帧)`，与拉流线程解耦；未连上首帧前发送黑帧兜底。
- **12 秒看门狗**：任何原因导致 12 秒无新帧写入，立即终止当前 FFmpeg 进程并触发下一轮重连（中转模块随之重新向云端申请新的流地址）。

实测该架构在 **3K 原生 2880×1620** 下从 `OBS Virtual Camera` 回读延迟稳定在约 1～2 秒且两分钟无增长，手机 App 关闭及锁屏状态下云端视频流不中断。

## 5. 凭证刷新限制

- `reqserver` 中 `crypt` 参数有效期约 300 秒，但通过 `access_token` 调接口可无限次换取新 `crypt`，因此日常无需重新抓包。
- 账号级 `access_token` 的有效期远长于 300 秒（通常数天到数周）。过期后官方 App 通过带原生库签名（`ZTELib.getQuery`）的 `/api/access_token/refresh` 接口刷新，`refreshToken` 存放在手机私有存储中，纯电脑离线难以直接复刻签名。
- 因此本工具采用务实的折中：平时纯电脑运行；仅当 `access_token` 过期时通过 ADB 从手机日志提取官方 App 刚发出的新请求 URL（或唤醒 App 触发请求后抓取），重新写入本地 `api_url.txt`。
