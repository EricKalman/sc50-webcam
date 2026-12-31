# Changelog

## 1.0.0 (2026-12-31)

- 首个公开发布版本 `sc50-webcam`：将中兴小兴看看 SC50 接入 Windows 虚拟摄像头（OBS Virtual Camera）。
- 支持 `--res 3k`（原生 2880×1620，默认）、`1080p`、`720p` 三种输出分辨率。
- 采用低延迟推流架构：FFmpeg `nobuffer` / `low_delay` / `passthrough` 参数 + 后台高速排空管道 + 单槽最新帧覆盖缓存，解决长时运行延迟累积（数十秒延迟）与断流冻结画面问题。
- 内置 12 秒无新帧看门狗自动重连、本地 RTSP-over-TLS 中转（CSeq 与 SDP `a=control` 重写、每次接入自动换新流地址）。
- 支持本地 `api_url.txt` 模板复用与首次无凭证文件时通过 ADB 自动提取官方 App 请求地址（自动刷新过期 `access_token`）。
- 默认请求 `quality=0` 以获取原生 3K 主码流。

版本发布页：<https://github.com/EricKalman/sc50-webcam/releases>
