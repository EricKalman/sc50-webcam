![sc50-webcam · 把中兴小兴看看 SC50 变成 Windows 3K 虚拟摄像头](https://raw.githubusercontent.com/EricKalman/sc50-webcam/f47c69442794f0ff65783e3c08683346a1d860f0/docs/banner.svg)

<h1 align="center">sc50-webcam</h1>

<p align="center">
  <a href="https://github.com/EricKalman/sc50-webcam/releases/tag/v1.0.0"><img src="https://img.shields.io/badge/版本-v1.0.0-111110?style=flat-square" alt="版本 v1.0.0"></a>
  <a href="#环境准备"><img src="https://img.shields.io/badge/平台-Windows%2010%20%2F%2011%20x64-00797C?style=flat-square" alt="Windows 10 / 11 x64"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-56e0e9?style=flat-square" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/代码许可-MIT-7ee2a8?style=flat-square" alt="MIT License"></a>
</p>

<p align="center">
  <strong><a href="https://github.com/EricKalman/sc50-webcam/releases/latest">下载 v1.0.0 便携源码包</a></strong>
  · <a href="https://erickalman.github.io/sc50-webcam/">项目介绍页</a>
  · <a href="docs/PROTOCOL.md">协议原理</a>
  · <a href="https://metamarker.top/">作者主页</a>
</p>

把 **中兴小兴看看 SC50 智能摄像机**变成 Windows 电脑的摄像头：在腾讯会议、微信、Zoom、钉钉、OBS 或浏览器里选择 **`OBS Virtual Camera`**，就能用上 SC50 的 **原生 3K（2880×1620）** 画面，**平时不用插手机，也不用一直开着手机 App**。

> [!IMPORTANT]
> **用之前请先知道这四件事**
> 1. **`api_url.txt` 是明文凭证文件**：里面存着含长期 `access_token` 的完整接口地址，已被 `.gitignore` 忽略，但**绝不能外发或上传**。删掉本地文件不等于撤销云端 token，怀疑泄露请在官方 App 里退出登录或改密。
> 2. **跳过了 TLS 证书链校验**：为兼容部分 Windows 证书报错，接口请求不校验证书链和主机名，**在公共 Wi-Fi 下存在被中间人截获 token 的风险**，请尽量在可信家庭网络使用。
> 3. **画面走厂商云端中继**：这不是纯局域网直连，端到端延迟约 1～2 秒，但本工具保证它**不会随运行时间越滚越大**。
> 4. **非官方客户端访问**：本工具与中兴官方无关，使用云端接口可能受厂商条款约束、随时失效或被限流。仅限**个人自有设备**学习与个人使用，禁止偷拍或未经授权的监控。

## 功能亮点

| 特性 | 说明 |
| :--- | :--- |
| **原生 3K 直出** | 默认请求主码流 `quality=0`，原生输出 `2880×1620 @ 20fps`（H.265）不缩放；另有 `1080p`、`720p` 档位 |
| **延迟不滚雪球** | FFmpeg 低延迟参数 + 后台高速排空管道 + 「单槽覆盖，只发最新帧」，旧帧直接丢弃 |
| **平时不依赖手机** | 走云端中继（`reqtype=3`），手机 App 强杀、锁屏后云端依然持续发流 |
| **12 秒断流自愈** | 12 秒没有新帧自动结束当前解码进程、申请新流地址重连，不冻结在最后一帧 |
| **纯源码、零捆绑** | 仓库只有原创 Python 源码，不捆绑 OBS、FFmpeg 或 ADB 二进制 |

## 它是怎么接进电脑的

SC50 的 Type-C 口只供电（5V / 1.5A），不提供 USB UVC 视频输出；局域网也没开放标准 RTSP 或 ONVIF。所以画面走「云端中继 → 本地转封装 → 虚拟摄像头」这条路：

| 环节 | 做了什么 | 对应模块 |
| :--- | :--- | :--- |
| ① 云端取流地址 | 调官方接口申请约 300 秒有效期的临时流地址（过期自动换新） | `token_provider.py` |
| ② 本地 TLS 中转 | 仅监听 `127.0.0.1:18554`，解封装 RTSP over TLS，修正 CSeq 和 SDP 地址 | `rtsp_relay.py` |
| ③ 低延迟解码 | FFmpeg 关掉默认探测缓冲与重排队列，把 H.265 解成原始帧 | `sc50_webcam.py` |
| ④ 单槽喂帧 | 后台线程读空管道只留最新帧；主线程按 20fps 推给虚拟摄像头 | `sc50_webcam.py` |
| ⑤ 电脑软件调用 | 在会议软件或 OBS 里选择 `OBS Virtual Camera` 作为摄像头 | 第三方软件 |

更细的协议参数、TLS 坑位与实测数据见 [docs/PROTOCOL.md](docs/PROTOCOL.md)（文中的凭证与设备 ID 均为占位符）。

## 安装方法

### 准备环境

| 依赖 | 获取方式 | 什么时候需要 |
| :--- | :--- | :--- |
| **Python 3.10+**（64 位） | <https://www.python.org/>（安装勾选 `Add Python to PATH`） | 每次运行都需要 |
| **OBS Studio** | 官网 <https://obsproject.com/>，安装时保持默认勾选虚拟摄像头 | 只借用驱动，**平时不用打开 OBS 主程序** |
| **FFmpeg** | 无需单独下载：装 Python 依赖时会自动带上 `imageio-ffmpeg` 的 FFmpeg | 解码视频 |
| **ADB（Platform-Tools）** | Google 官方 <https://developer.android.com/tools/releases/platform-tools> | **仅首次获取凭证或 token 过期时**需要 |

ADB 可选三种放法：把解压出的 `platform-tools/` 文件夹放到项目根目录（已被 `.gitignore` 忽略）；或把 `adb.exe` 加入系统 `PATH`；或设环境变量 `ADB_PATH` 指向 `adb.exe`。

### 获取代码与依赖

**方式 A：下载便携压缩包（推荐普通用户）**

1. 下载 [`sc50-webcam-1.0.0-portable.zip`](https://github.com/EricKalman/sc50-webcam/releases/latest/download/sc50-webcam-1.0.0-portable.zip) 和旁边的 [`.sha256.txt`](https://github.com/EricKalman/sc50-webcam/releases/latest/download/sc50-webcam-1.0.0-portable.zip.sha256.txt)。
2. 核对哈希后**完整解压**（不要直接在压缩包预览窗口里双击 `.bat`）：

   ```powershell
   Get-FileHash .\sc50-webcam-1.0.0-portable.zip -Algorithm SHA256
   Get-Content .\sc50-webcam-1.0.0-portable.zip.sha256.txt
   ```

**方式 B：从 Git 克隆源码**

```powershell
git clone https://github.com/EricKalman/sc50-webcam.git
cd sc50-webcam
```

两种方式都需要在目录里执行一次依赖安装（可以装进虚拟环境）：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## 快速开始

1. 手机上装好官方「小兴看看」App 并绑定 SC50，确认 App 里能正常看实时画面。
2. **首次取凭证**：用 USB 线连接你自己的手机和电脑，手机开启「开发者选项 → USB 调试」并允许这台电脑调试。项目根目录没有 `api_url.txt` 也没关系，程序会自动从手机官方 App 的日志读取请求地址，验证可用后写入本地 `api_url.txt`。
3. **启动推流**（二选一）：

   | 启动方式 | 输出分辨率 | 适合场景 |
   | :--- | :--- | :--- |
   | 双击 `start_webcam.bat` | 2880×1620（原生 3K） | 画质最好；部分会议软件预览可能不支持非标比例 |
   | 双击 `start_webcam_1080p.bat` | 1920×1080（1080P） | **兼容性最好，日常开会推荐** |

   也可以在激活虚拟环境后带参数运行：

   ```powershell
   python sc50_webcam.py --res 3k      # 原生 3K（默认）
   python sc50_webcam.py --res 1080p   # 标准 1080P
   python sc50_webcam.py --res 720p    # 轻量 720P
   python sc50_webcam.py --fps 20 --port 18554
   ```

4. 打开会议软件或 OBS，把摄像头选为 **`OBS Virtual Camera`**。
5. **停止推流**：按 `Ctrl + C` 或直接关闭命令行窗口。

> [!TIP]
> 虚拟摄像头**只传画面、不传声音**。开会时请单独把麦克风选为电脑自带麦克风或耳机。若 3K 画面在会议软件里黑屏，换 `1080p` 档位试试（很多会议软件本身也只编码 1080P 发给对方）。

## 为什么不会越用越卡

常见 RTSP 拉流脚本刚开始很流畅，跑几分钟后延迟却涨到几十秒。原因与对策如下：

- **默认探测缓冲太大**：FFmpeg 默认会先缓冲几 MB 再解码，在约 0.8Mbps 的低码率下，几 MB 就是几十秒画面。这里改成 `-probesize 32 -analyzeduration 0 -fflags nobuffer -fps_mode passthrough`。
- **FIFO 队列先进先出**：普通管道里如果旧帧一直排在前面慢慢读，初始积压就永远消不掉。本工具用后台线程几毫秒读空管道并**覆盖写入单槽变量**，中间哪怕堆了 10 帧也直接丢掉，只留最后一帧。
- **断流主循环卡死**：拉流、读帧和喂虚拟摄像头不再绑死在同一个阻塞循环里，并加上 **12 秒看门狗**，断流就重启解码会话换一条新流地址。

## 常见问题（FAQ）

<details>
<summary><strong>Q1：平时必须一直插着手机或开着中兴 App 吗？</strong></summary>

不用。平时播放完全不需要手机，实测强杀手机 App 并锁屏后，云端依然持续给电脑发 20fps 视频流。只有总凭证（`access_token`）过期、取流接口报错时，才需要临时用 USB 连一下手机并保持 USB 调试授权，程序会自动唤醒官方 App 抓取新地址并写回 `api_url.txt`，抓完就能拔掉数据线。

</details>

<details>
<summary><strong>Q2：为什么延迟是 1～2 秒而不是 USB 摄像头那样的几十毫秒？</strong></summary>

因为画面经过中兴云端服务器中继，摄像头端 H.265 编码和云端转发本身就有约 1～2 秒固有延迟。本项目解决的是「延迟随时间越来越长」的问题，不是消除云端物理链路本身的延迟。

</details>

<details>
<summary><strong>Q3：在会议软件里画面模糊或黑屏？</strong></summary>

部分会议软件会限制自身采集上限（例如只编码 720P / 1080P 发给对方），或对 `2880×1620` 非标分辨率预览兼容性差。优先改用 `start_webcam_1080p.bat`。环境变量 `SC50_QUALITY` 可覆盖上游码流请求档位（默认 `0`），`SC50_FFMPEG` 可指定自定义 FFmpeg 路径。

</details>

<details>
<summary><strong>Q4：手动准备 api_url.txt 的格式是什么？</strong></summary>

就是一条完整的官方取流接口 URL（形如 `https://ossx-link.ztehome.com.cn:5443/api/appgw/v1/api/v3/get-stream-token?...`），以 UTF-8 单行纯文本保存在项目根目录 `api_url.txt`。程序每次启动只用其中的参数向接口申请新鲜的短时效流地址。格式错误或参数不全时程序会按凭证失效处理并尝试走 ADB 刷新。

</details>

<details>
<summary><strong>Q5：支持其他型号的中兴摄像机吗？</strong></summary>

代码按官方「小兴看看」App（包名 `com.zte.smarthome`）的取流接口工作，同平台其他型号理论上可能也能走通，但**目前只在 SC50 上实测过**。其他型号的清晰度档位和参数行为不保证一致，欢迎在 [Issues](https://github.com/EricKalman/sc50-webcam/issues) 反馈脱敏后的测试结果。

</details>

## 隐私与安全边界说明

- **关于 ADB 日志读取**：工具只在你本人授权 USB 调试的手机上读取非特权 `adb logcat` 缓冲区，不需要 Root、不解包 App、不读私有目录。日志里可能同时包含其他参数，所以原始日志同样不要外发。
- **关于上游 TLS**：代码里的 `ssl._create_unverified_context()` 是为了绕过部分 Windows SChannel 证书链报错（如 `0x80090325`）。HTTPS 内容仍有加密，但失去了对服务器身份的证书验证。如果你有保持兼容的恢复证书校验方案，欢迎提 PR。
- **关于云端链路**：`encryptmode=0` 表示 RTP 视频载荷未做二次端到端加密（传输层有 TLS），删除本地配置也不会清除厂商云端已有的日志。
- **关于 OBS 下游**：画面交给 `OBS Virtual Camera` 后会被谁录制或推流，取决于你在会议软件/OBS 里的操作，本工具无法控制。

详见 [隐私说明](PRIVACY.md) 与 [安全报告指南](SECURITY.md)。

## 运行单元测试

测试只覆盖命令构造、RTSP 报文重写和 URL 参数替换等纯函数，**不访问摄像头、不联网、不需要手机**：

```powershell
python -m unittest discover -s tests -v
```

## 文档索引与许可

| 文档 | 说明 |
| :--- | :--- |
| [CONTRIBUTING.md](CONTRIBUTING.md) / [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | 参与贡献指南与社区行为准则 |
| [SECURITY.md](SECURITY.md) / [PRIVACY.md](PRIVACY.md) | 安全漏洞私密报告方式与隐私数据说明 |
| [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) | 第三方依赖来源、许可证与署名 |
| [CHANGELOG.md](CHANGELOG.md) / [LICENSE](LICENSE) | 版本变更记录与 MIT 许可原文 |

- **自有代码许可**：本仓库原创 Python 代码按 [MIT License](LICENSE) 授权，`Copyright (c) 2026 EricKalman`。
- **第三方依赖许可**：`pyvirtualcam` 与 OBS Studio 为 **GPL-2.0**；`imageio-ffmpeg` 包装器为 BSD-2-Clause（其下载的 FFmpeg 二进制依构建遵循 LGPL/GPL，含 `nonfree` 组件的构建禁止再分发）；`numpy` 为 BSD-3-Clause；ADB 遵循 Google Platform-Tools 条款。本仓库**不捆绑**它们的分发副本。
- **商标与非官方声明**：“中兴”“小兴看看”和“OBS”分别为其各自权利人的名称或商标。本项目为个人开源工具，与中兴通讯股份有限公司及其子公司无任何隶属或官方合作关系。
