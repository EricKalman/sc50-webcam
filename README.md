![sc50-webcam · SC50 接入 Windows 虚拟摄像头](docs/banner.svg)

# sc50-webcam

[![版本](https://img.shields.io/badge/Release-v1.0.0-111110)](https://github.com/EricKalman/sc50-webcam/releases/tag/v1.0.0) [![系统](https://img.shields.io/badge/Windows-10%20%2F%2011%20x64-00797C)](#环境准备) [![Python](https://img.shields.io/badge/Python-3.10%2B-56e0e9)](https://www.python.org/) [![代码许可](https://img.shields.io/badge/Code-MIT-7ee2a8)](LICENSE)

把 **中兴小兴看看 SC50 智能摄像机** 变成 Windows 电脑的摄像头：在腾讯会议、微信、Zoom、钉钉、OBS 或浏览器里选择 **`OBS Virtual Camera`**，就能直接用 SC50 的 **原生 3K（2880×1620）** 画面，**平时不需要插手机、也不需要一直开着手机 App**。

**[下载 v1.0.0 便携源码包](https://github.com/EricKalman/sc50-webcam/releases/latest)**　·　[项目介绍页](https://erickalman.github.io/sc50-webcam/)　·　[协议与实现原理](docs/PROTOCOL.md)　·　[作者主页](https://metamarker.top/)

[安装方法](#环境准备) · [快速开始](#快速开始) · [低延迟原理](#为什么不会越用越卡) · [隐私与风险](#隐私与风险边界) · [许可与署名](THIRD_PARTY_NOTICES.md) · [贡献指南](CONTRIBUTING.md) · [安全报告](SECURITY.md) · [隐私政策](PRIVACY.md) · [行为准则](CODE_OF_CONDUCT.md) · [更新日志](CHANGELOG.md)

![项目配图](docs/card.svg)

## 功能亮点

- **原生 3K 清晰度**：中兴云端主码流本身输出 `2880×1620 @ 20fps`（H.265）。默认原生尺寸直推不缩放，另提供 `1080p` 和 `720p` 档位。
- **低延迟、不随时间变慢**：FFmpeg 低延迟参数 + 后台线程高速排空管道 + **“单槽覆盖、只发最新帧”** 推流架构，杜绝先进先出（FIFO）队列积压导致的几十秒延迟滚雪球。实测云端链路端到端延迟稳定在 **约 1～2 秒**。
- **不依赖手机实时在线**：走中兴云端中继（`reqtype=3`），手机 App 强杀、手机锁屏后云端依然持续发流。
- **断流自动恢复**：内置 **12 秒无新帧看门狗** 与自动重连，断流后自动重新申请流鉴权地址；重连瞬间发送黑帧/最新帧，不让虚拟摄像头永远卡在最后一帧。
- **本机本地中转（无第三方自建服务器）、仓库零捆绑二进制**：本仓库只含 Python 原创源码。OBS 虚拟摄像头驱动、FFmpeg、ADB 均由你自己从官方渠道安装（见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)）。

## 硬件边界与数据链路

SC50 的 Type-C 口只供电（5V/1.5A），**不提供 USB UVC 视频输出**；局域网也没有开放标准 RTSP 或 ONVIF。所以画面走的是厂商云端中继，在本地转成虚拟摄像头：

```text
中兴 SC50 摄像机
   │  云端加密中继（RTSP over TLS，端口 8000）
   ▼
rtsp_relay.py  （仅监听 127.0.0.1：TLS 解封装、CSeq / SDP 地址重写、每次接入自动换新流地址）
   │  本地明文 rtsp://127.0.0.1:18554/sc50
   ▼
FFmpeg         （低延迟参数解码 H.265 为原始帧）
   │  管道传输 + 单槽最新帧覆盖缓存
   ▼
pyvirtualcam   （以固定 fps 持续推送给 Windows DirectShow 设备）
   ▼
OBS Virtual Camera ──► 会议软件 / 浏览器 / OBS（请选择它作为摄像头）
```

完整协议与参数实测记录见 [docs/PROTOCOL.md](docs/PROTOCOL.md)（所有凭证、设备 ID 均为占位符）。

## 环境准备

1. **Windows 10 / 11 x64** 与 **Python 3.10+**（安装时勾选 `Add Python to PATH`）。
2. **OBS Studio**（只需它的官方虚拟摄像头驱动，**不需要打开 OBS 主程序**）：
   - 官网下载安装：<https://obsproject.com/>（安装时保持勾选虚拟摄像头组件）。
3. **FFmpeg 与 Python 依赖**：

   ```powershell
   git clone https://github.com/EricKalman/sc50-webcam.git
   cd sc50-webcam
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   `requirements.txt` 包含 `numpy`、`pyvirtualcam` 和 `imageio-ffmpeg`（后者会自动下载自带 FFmpeg 可执行文件，无需手动装 FFmpeg；也可自行安装 FFmpeg 到 PATH，或用环境变量 `SC50_FFMPEG` 指定路径）。

4. **ADB / Platform-Tools（仅首次获取凭证或长期凭证过期时需要）**：
   - 从 Google 官方下载：<https://developer.android.com/tools/releases/platform-tools>
   - 三选一配置：解压到项目根目录下的 `platform-tools/` 文件夹（已被 `.gitignore` 忽略）；或把 `adb.exe` 所在目录加入系统 `PATH`；或设置环境变量 `ADB_PATH` 指向 `adb.exe`。

### 也可以直接下载打包好的源码压缩包

从 [Releases](https://github.com/EricKalman/sc50-webcam/releases/latest) 下载 [`sc50-webcam-1.0.0-portable.zip`](https://github.com/EricKalman/sc50-webcam/releases/latest/download/sc50-webcam-1.0.0-portable.zip) 和同名 [`.sha256.txt`](https://github.com/EricKalman/sc50-webcam/releases/latest/download/sc50-webcam-1.0.0-portable.zip.sha256.txt)，核对哈希后完整解压（**不要在压缩包预览窗口里直接双击运行**）：

```powershell
Get-FileHash .\sc50-webcam-1.0.0-portable.zip -Algorithm SHA256
Get-Content .\sc50-webcam-1.0.0-portable.zip.sha256.txt
```

解压后仍需执行 `python -m pip install -r requirements.txt` 安装运行依赖。

## 快速开始

1. 手机上安装官方 **“小兴看看”** App，并绑定你的 SC50（确认手机 App 内能正常看到实时画面）。
2. **首次运行（获取凭证）**：
   - 用 USB 数据线连接你自己的手机和电脑，手机开启 **开发者选项 → USB 调试**，并在手机弹窗中允许这台电脑调试。
   - 项目根目录**没有** `api_url.txt` 也没关系。直接启动，程序会自动通过 ADB 从你手机官方 App 的日志中读取接口请求地址和 `access_token`，验证可用后保存到本地 `api_url.txt`（该文件已被 `.gitignore` 忽略，**切勿上传或发给别人**）。
3. 启动推流（Windows 下可直接双击 `.bat`，或在虚拟环境里运行命令）：
   - 双击 `start_webcam.bat`：默认 **3K（2880×1620）**。
   - 双击 `start_webcam_1080p.bat`：**1080P（1920×1080）**，兼容性最好，适合不支持非标 3K 输入的会议软件。
   - 或在命令行里运行（可带参数）：

     ```powershell
     python sc50_webcam.py --res 3k      # 原生 3K（默认）：2880×1620
     python sc50_webcam.py --res 1080p   # 兼容 1080P：1920×1080
     python sc50_webcam.py --res 720p    # 轻量 720P：1280×720
     python sc50_webcam.py --fps 20 --port 18554
     ```

4. 打开会议软件或 OBS，把摄像头设备选为 **`OBS Virtual Camera`**。
   - **虚拟摄像头只传画面不传声音**：开会时麦克风请单独选电脑自带麦克风或耳机。
   - 首次启动后弹出取流窗口属正常现象，等几秒看到画面即可。
5. **停止推流**：关闭命令行窗口，或在窗口里按 `Ctrl + C`。停止后 `api_url.txt` 仍保留在本地供下次启动复用，直到凭证过期。

## 分辨率档位怎么选

| 档位 | 输出分辨率 | 适用场景 |
|---|---|---|
| `3k`（默认） | 2880×1620 | 原生主码流直出，不缩放，画质最好；部分会议软件预览可能不支持非标比例 |
| `1080p` | 1920×1080 | 标准 16:9，会议软件兼容性最好（推荐日常开会使用） |
| `720p` | 1280×720 | 低配置电脑、轻量网页调用，CPU 占用最低 |

环境变量 `SC50_QUALITY` 可覆盖上游码流请求档位（默认 `0` 为主码流 3K），详见 `docs/PROTOCOL.md`。

## 为什么不会越用越卡

常见 RTSP 拉流脚本用默认 FFmpeg 参数 + 普通管道慢读，刚开始没问题，几分钟后延迟越滚越大，甚至卡住不动。本项目做了三件事：

1. **关掉 FFmpeg 默认缓冲**：`-probesize 32 -analyzeduration 0 -fflags nobuffer -flags low_delay -fps_mode passthrough`，避免默认 5MB 探测缓冲在 0.8Mbps 低码率下囤积几十秒画面。
2. **后台线程几毫秒读空管道，只留最新一帧**：即使中途堆积了 10 帧旧画面，也会立刻全部读完并用最新帧覆盖单槽缓存，旧帧直接丢弃，延迟不会累积。
3. **推流和拉流解耦 + 12 秒看门狗**：主线程始终按目标帧率向虚拟摄像头送帧；连续 12 秒没有新帧写入就主动杀掉当前 FFmpeg 进程并重新申请新流地址重连。

## 常见问题（FAQ）

> **快速风险提示**：`api_url.txt` 含明文长期 `access_token`（删除文件不等于撤销服务端 token，怀疑泄露请在官方 App 退出登录或改密）；接口 HTTPS 跳过了证书链和主机名校验，**在公共网络下存在被中间人截获 token 的风险**；非官方访问云端接口可能违反厂商服务条款并被限流或封号。

**Q1：平时必须一直插着手机或开着中兴 App 吗？**
不用。平时拉流完全在电脑上进行，实测强杀手机 App 并锁屏后云端仍持续发 20fps 视频流。只有账号总凭证（`access_token`）过期、取流接口报错时，才需要临时用 USB 连一下手机并保持 USB 调试授权：程序会自动唤醒官方 App 获取新请求地址并写回 `api_url.txt`，抓完即可拔掉数据线。

**Q2：为什么延迟是 1～2 秒而不是几十毫秒？**
画面走的是中兴云端服务器中继，摄像头 H.265 编码和云端转发本身就有约 1～2 秒固有延迟。本项目保证的是这 1～2 秒**不随运行时间增长**，做不到 USB 摄像头那种几十毫秒级直连延迟。

**Q3：在会议软件里黑屏或画面很糊？**
部分会议软件会限制自身采集上限（例如只编码 720P/1080P 发给对方），或对 `2880×1620` 非标分辨率预览兼容性差。遇到黑屏请改用 `start_webcam_1080p.bat`。

**Q4：手动准备 `api_url.txt` 的格式？**
就是一条完整的官方取流接口 URL（形如 `https://ossx-link.ztehome.com.cn:5443/api/appgw/v1/api/v3/get-stream-token?...`），以 UTF-8 单行纯文本保存到项目根目录 `api_url.txt`。程序每次启动只取其中参数向接口申请新鲜的 300 秒短时效流地址，总 `access_token` 过期前无需手机参与。

**Q5：支持其他型号的中兴摄像机吗？**
代码按中兴小兴看看 App（包名 `com.zte.smarthome`）的 `get-stream-token` 接口工作，理论上同平台机型可能也能走通，但仅在 SC50 上实测过。其他型号不保证分辨率与参数行为，欢迎反馈脱敏结果。

## 隐私与风险边界

使用这类工具前，请务必读清楚以下几点：

- **`api_url.txt` 含长期登录凭证，且以纯文本明文保存。** 谁拿到它，谁就可能尝试访问你绑定设备的取流接口。本仓库已把它加入 `.gitignore`，但你**绝不能**把它发到 Issue、群聊、截图或公开网盘。换电脑或共享电脑时注意清理。
- **HTTPS 请求跳过了证书链校验。** 为兼容部分环境证书链报错（以及上游 RTSP over TLS 的证书问题），当前代码在接口请求和中转连接里使用了 `ssl._create_unverified_context()`。这能避免 Windows SChannel 报错，但意味着连接上游时**不校验服务器证书链**，在不可信公共网络（如机场/酒店 Wi-Fi）存在中间人风险，请尽量在自己信任的网络上使用。
- **ADB 读取的是你自己手机的系统日志。** 本工具仅在用户本人连接并授权 USB 调试的手机上运行 `adb logcat`，用于提取官方 App 打印出的 `get-stream-token` 请求 URL。它不需要 Root、不解包 App、不访问手机私有目录，但也可能读到日志里同时间段出现的其他参数，所以 `api_url.txt` 和原始 `logcat` 导出文件都要妥善保管。
- **平台规则与账号风险。** 本工具利用官方 App 自身使用的云端取流接口，与中兴官方没有任何隶属或授权关系。非官方客户端访问云端接口可能违反厂商服务条款，存在接口随时变动失效、限流或账号限制的风险。仅供**个人自有设备**学习与个人使用，请勿商用分发、批量抓取、绕过他人设备权限或在未经同意的情况下拍摄他人。
- **云端传输、非局域网直连。** 视频会经过中兴云端服务器中转（并非纯局域网离线流），且 `encryptmode=0` 表示 RTP 载荷未做二次端到端加密（传输层有 TLS）。对隐私极度敏感的场景请自行权衡。

更多细节见 [隐私说明](PRIVACY.md) 与 [安全报告指南](SECURITY.md)。

## 运行单元测试

单元测试只测试命令构造、RTSP 报文重写与 URL 参数处理等纯函数，**不访问摄像头、不联网、不需要手机**：

```powershell
python -m unittest discover -s tests -v
```

## 参与项目与许可

- 维护者：[@EricKalman](https://github.com/EricKalman)。欢迎按 [贡献指南](CONTRIBUTING.md) 提交问题或 Pull Request，并请遵守 [行为准则](CODE_OF_CONDUCT.md)。公开反馈前请删掉日志里的 `access_token`、`crypt`、`uid`、`oid`、`phoneid` 等参数。
- 自有 Python 源码按 [MIT License](LICENSE)（Copyright (c) 2026 EricKalman）授权。
- 第三方依赖与工具各自保留上游许可（`pyvirtualcam` 与 OBS 为 GPL-2.0，`imageio-ffmpeg` 为 BSD-2-Clause 且其下载的 FFmpeg 二进制按具体构建遵循 LGPL/GPL，`numpy` 为 BSD-3-Clause，ADB 遵循 Google Platform-Tools 条款）。本仓库不捆绑它们的分发副本，详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
