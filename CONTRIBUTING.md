# 参与 sc50-webcam

<p align="left"><a href="README.md">← 返回 README</a>　·　<a href="SECURITY.md">安全报告</a>　·　<a href="CODE_OF_CONDUCT.md">行为准则</a>　·　<a href="PRIVACY.md">隐私说明</a></p>

感谢你愿意帮忙改进这个小工具。项目刻意保持**轻量、纯 Python 源码、少依赖**的风格，希望改动也延续这个方向。维护者：[@EricKalman](https://github.com/EricKalman)。

## 开始前必读

- 先浏览 [隐私说明](PRIVACY.md)，搞清楚 `api_url.txt`、`access_token` 和 ADB 日志分别涉及哪些敏感信息。
- 安全漏洞请走 [私密安全报告](SECURITY.md)，不要直接发公开 Issue。
- 讨论与协作请遵守 [行为准则](CODE_OF_CONDUCT.md)。

> [!WARNING]
> **禁止提交的敏感内容**：`api_url.txt`、真实 `access_token` / `crypt` 参数、设备序列号、原始 `logcat` 导出文件、家庭摄像头实拍截图，以及个人电脑的用户名路径。提 Issue 前请手动检查报错文本，把 `access_token=`、`crypt=`、`uid=`、`oid=`、`phoneid=` 后面的值替换掉。

## 提交 Issue

请到 [Issues](https://github.com/EricKalman/sc50-webcam/issues/new) 提交，最好按下面几项写清楚：

| 项目 | 写什么 |
| :--- | :--- |
| **环境** | Windows 版本、Python 版本（`python --version`）、运行的是源码还是便携压缩包 |
| **档位与软件** | 输出档位（`3k` / `1080p` / `720p`）以及调用摄像头的软件（OBS、腾讯会议、浏览器等） |
| **现象** | 可复现步骤（例如「推流 15 分钟后延迟从 2 秒涨到 40 秒」「切 1080p 后黑屏」） |
| **脱敏报错** | 去掉 token 和地址参数后的报错文本或状态码 |

## 提交代码修改（Pull Request）

1. **拉分支**：Fork 仓库，从 `main` 切一个简短的功能分支（如 `fix/watchdog-reconnect`）。
2. **保持简洁**：优先用纯 Python 和标准库实现。纯函数逻辑（命令参数构造、RTSP 报文重写、URL 参数替换）请补充单元测试到 `tests/test_core.py`。
3. **离线跑测试**：

   ```powershell
   python -m unittest discover -s tests -v
   ```

   测试必须能在**没有摄像头、没有手机、不联网**的环境下通过。不要在测试里真的去采集摄像头画面或连接私人云端账号。

4. **自查暂存区**：提交前运行 `git status` 和 `git diff --cached`，确认没有混入 `api_url.txt`、`platform-tools/`、本地 `.bat` 配置或虚拟环境目录。

### PR 说明里请写清楚

- 解决了什么具体问题，对应的 Issue 编号（如有）。
- 是否做过真机实测；做过的请写明机型、档位和观察到的延迟/稳定性变化。
- 如果改了 ADB 或云端接口逻辑，请写清带来的风险和回退方式。

## 许可与知识产权约定

- 本项目自有代码按 [MIT](LICENSE) 许可开源；你提交并被合并的原创代码默认按该 MIT 许可提供，请确保你拥有提交内容的版权或授权。
- **不捆绑第三方二进制或闭源驱动**到仓库中。第三方组件如需新增依赖，请注明来源、版本和许可证。
- **不提交官方专有代码**：请勿提交反编译、反汇编官方 App 得到的专有代码、修改后的 APK 或受版权保护的非公开资源。本工具对官方 App 的使用仅限于非侵入式日志读取与正常的本机接口调用。
