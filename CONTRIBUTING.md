# 参与 sc50-webcam

感谢你愿意帮忙改进这个小工具。维护者是 [@EricKalman](https://github.com/EricKalman)。

## 开始前请先读

- [隐私说明](PRIVACY.md)：了解 `api_url.txt`、`access_token` 和 ADB 日志涉及哪些敏感数据。
- [安全报告指南](SECURITY.md)：安全漏洞请走私密渠道，不要直接开公开 Issue。
- [行为准则](CODE_OF_CONDUCT.md)。

## 提交 Issue

请在 [Issues](https://github.com/EricKalman/sc50-webcam/issues/new) 里尽量写清：

1. Windows 版本、Python 版本（`python --version`）以及运行的是源码还是便携压缩包。
2. 摄像头型号（默认针对 SC50）与输出档位（`3k` / `1080p` / `720p`）、调用它的软件（OBS、腾讯会议、浏览器等）。
3. 可复现的步骤与现象（例如「推流 15 分钟后延迟从 2 秒涨到 40 秒」「切 1080p 后黑屏」）。
4. **脱敏后的**报错文本。提交前务必搜索并替换掉 `access_token=`、`crypt=`、`uid=`、`oid=`、`phoneid=` 后面的值，以及本机用户名路径。

**不要**上传 `api_url.txt`、原始 `logcat` 文件、摄像头实拍截图或视频。

## 提交 Pull Request

1. Fork 仓库，从 `main` 切一个简短分支（如 `fix/watchdog-reconnect`）。
2. 尽量保持代码可读、结构轻量：本项目刻意只用少量纯 Python 模块完成中转和推流，不希望引入庞大的桌面框架或闭源依赖。
3. 纯函数逻辑（命令参数构造、RTSP 报文重写、URL 参数替换）请优先补充单元测试到 `tests/test_core.py`：

   ```powershell
   python -m unittest discover -s tests -v
   ```

   测试必须能在**没有摄像头、没有手机、不联网**的环境下通过；不要写测试时真的去调用系统摄像头或连接私人云端账号。
4. 说明你的改动解决了什么场景，以及是否做过真机实测（实测的机型、档位、观察到的延迟变化）。如果改了 ADB 或云端接口逻辑，请写清风险。
5. 用 `git diff --cached` 检查暂存内容，确认没有提交 `api_url.txt`、`platform-tools/`、本地 `.bat` 私人配置或虚拟环境目录。

项目自有代码按 [MIT](LICENSE) 许可开源。第三方代码或模型片段必须注明来源与许可证，不要把 GPL 闭源驱动二进制打包进本仓库。

请勿提交反编译、反汇编官方 App 得到的专有代码、修改后的 APK 或受版权保护的非公开资源。我们对官方 App 的使用仅限非侵入式日志读取与本机接口调用。
