# 安全与隐私问题报告

维护者：**[@EricKalman](https://github.com/EricKalman)**。优先支持最新 Release 版本（当前 `v1.0.0`）。个人业余维护，一般会在 7 天内确认收到私密报告。

## 什么值得报告

- 本地 RTSP 中转端口（默认 `127.0.0.1:18554`）意外暴露给非本机地址、未授权第三方可读取你本地流的情况。
- 程序在控制台、异常堆栈或日志中**意外完整打印 `access_token` / `crypt` 等凭证**的情况。
- `api_url.txt` 读写权限、路径遍历或凭证被写入非预期位置的问题。
- 你怀疑自己的摄像头凭证在不知情的情况下被发送到了非预期服务器。

## 怎么报告（私密渠道）

1. 首选：进入本仓库 **Security → [Report a vulnerability](https://github.com/EricKalman/sc50-webcam/security/advisories/new)** 创建私密安全公告。只有维护者能看到。
2. 如果该入口不可用：在 [Issues](https://github.com/EricKalman/sc50-webcam/issues/new) 只发一句「希望申请私密安全报告渠道」，**不要在公开 Issue 里贴漏洞细节或凭证**。

## 报告时请不要附带

- 真实的 `access_token`、`crypt`、`uid`、`oid`、`phoneid`、设备序列号或完整 `api_url.txt` 内容（请用 `<已脱敏>` 替换）。
- 真实家庭摄像头画面、家庭环境截图或你的公网 IP。
- 他人设备的账号、手机号或凭证。

## 已知安全折中（属于设计现状，会公开讨论而非隐藏）

- **跳过 TLS 证书链校验**：`token_provider.py` 和 `rtsp_relay.py` 使用 `ssl._create_unverified_context()` 绕过部分 Windows 环境的 SChannel 证书链报错。已知代价是无法防范针对上游连接的网络中间人攻击，详见 [隐私说明](PRIVACY.md)。若你有在不改坏上游兼容的前提下恢复证书校验或自定义根证书的改进方案，欢迎提交 PR。
- **`api_url.txt` 明文存储**：当前是 UTF-8 明文文件，未做 DPAPI 或钥匙串加密。如果你希望贡献 Windows DPAPI 加密存储支持，欢迎按贡献指南讨论实现。

修复进展会在私密公告确认修复方案后通过 Release 和 CHANGELOG 公开说明。
