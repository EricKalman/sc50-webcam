# 第三方组件、许可证与署名说明

本项目（`sc50-webcam`）的自有 Python 源码按 **MIT License**（`Copyright (c) 2026 EricKalman`）发布。本仓库**不包含、不捆绑** OBS Studio 安装程序、OBS 虚拟摄像头驱动、FFmpeg 可执行文件、Android Platform-Tools（ADB）或任何预编译第三方二进制。

你在运行前通过 `pip install -r requirements.txt` 或官网自行安装下列组件时，它们分别受各自的上游许可证约束：

## 运行时 Python 依赖

| 依赖 | 用途 | 上游许可证 | 来源 |
|---|---|---|---|
| `numpy` | 帧缓冲数组视图与零拷贝传递 | BSD-3-Clause | <https://github.com/numpy/numpy> |
| `pyvirtualcam` | 向 Windows 虚拟摄像头（OBS Virtual Camera / DirectShow）推送帧 | **GPL-2.0**（上游仓库 LICENSE 采用 GNU GPL v2；其 Windows 后端使用 OBS 虚拟摄像头接口） | <https://github.com/letmaik/pyvirtualcam> |
| Python 解释器 | 运行本项目的语言运行时（自行从官网安装） | PSF License | <https://www.python.org/> |
| `imageio-ffmpeg` | Python 包装器，定位并提供 FFmpeg 可执行文件路径 | 包装器代码 **BSD-2-Clause**；它下载的 **FFmpeg 二进制** 根据构建配置遵循 **LGPL-2.1+ 或 GPL-2.0+**，含 `nonfree` 组件的构建禁止再分发（具体见其附带的构建说明） | <https://github.com/imageio/imageio-ffmpeg> · FFmpeg <https://ffmpeg.org/> |

> **关于 GPL 依赖的说明**：`sc50-webcam` 的源码仓库本身以 MIT 许可发布，不内嵌或静态链接 GPL 组件，也不随仓库分发 `pyvirtualcam` 或 OBS 的任何文件。运行时会调用你本机独立安装的 `pyvirtualcam` 包和 OBS 虚拟摄像头驱动。如果你准备将**捆绑了 `pyvirtualcam` 或 FFmpeg 可执行文件**的整体二进制重新打包再分发，请务必自行遵守对应 GPL / LGPL 的源码提供与许可传递义务（例如 GPL 程序需一并提供对应源码，FFmpeg 需提供对应构建源码或许可文本）。最干净的做法是像本仓库一样只分发原创 Python 源码，让用户通过官方 `pip` 自行安装依赖。

## 外部运行工具与驱动（用户自行从官网安装）

| 组件 | 用途 | 许可 / 使用条款 | 官方获取渠道 |
|---|---|---|---|
| OBS Studio / OBS Virtual Camera | 注册并提供 Windows DirectShow 虚拟摄像头设备 | GPL-2.0-or-later（OBS Studio 开源项目） | <https://obsproject.com/> |
| Android Platform-Tools（`adb.exe` 等） | 首次或 token 过期时读取本机已授权手机的调试日志 | Android SDK Platform-Tools 许可 / Google 条款（含 Apache-2.0 开源部分） | <https://developer.android.com/tools/releases/platform-tools> |
| FFmpeg（如手动安装） | H.265 RTSP 流低延迟解码 | LGPL-2.1-or-later / GPL（取决于编译选项） | <https://ffmpeg.org/> |

## 品牌与商标声明

- “中兴”“小兴看看”（ZTE / 小兴看看）是其各自权利人的商标或产品名称。本项目为独立的第三方个人工具，与中兴通讯股份有限公司及其子公司**无隶属、赞助或官方合作关系**。
- “OBS”与 OBS Studio 为其项目团队的商标/名称，本项目仅声明兼容其官方虚拟摄像头驱动。
