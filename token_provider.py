"""
token_provider.py
管理 ZTE 小兴看看 get-stream-token 接口请求地址与 access_token 自动续期。

设计原则：
- 本地凭证只保存在仓库根目录的 api_url.txt（已被 .gitignore 忽略，切勿提交）。
- 首次使用或凭证失效时，自动通过 ADB 从手机日志提取新的请求地址 / access_token。
- 平时播放流时完全不需要手机连接；只有 access_token 过期时才需要临时用 USB 连接一次手机。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import ssl
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode, urlunsplit

BASE_DIR = Path(__file__).resolve().parent
API_URL_FILE = BASE_DIR / "api_url.txt"
APP_PACKAGE = "com.zte.smarthome"

# 从 logcat 文本中匹配完整的 get-stream-token 请求 URL
API_URL_REGEX = r"https://ossx-link\.ztehome\.com\.cn:5443/[^\s'\"]*get-stream-token\?[^\s'\"]+"
ACCESS_TOKEN_REGEX = r"access_token=([A-Za-z0-9._-]+)"

_SSL_CTX = ssl._create_unverified_context()
_lock = threading.Lock()
_last_adb_attempt = 0.0


def load_api_url() -> str | None:
    if API_URL_FILE.exists():
        val = API_URL_FILE.read_text(encoding="utf-8").strip()
        return val or None
    return None


def save_api_url(url: str) -> None:
    API_URL_FILE.write_text(url.strip(), encoding="utf-8")


def replace_url_token(url: str, new_token: str) -> str:
    """替换 URL 查询参数中的 access_token，保留其余参数原样。"""
    parts = urlsplit(url)
    qs = parse_qs(parts.query, keep_blank_values=True)
    qs["access_token"] = [new_token]
    return urlunsplit((
        parts.scheme, parts.netloc, parts.path,
        urlencode(qs, doseq=True), parts.fragment,
    ))


def with_url_param(url: str, key: str, value: str) -> str:
    """设置或覆盖 URL 中的某个查询参数（纯函数）。"""
    parts = urlsplit(url)
    qs = parse_qs(parts.query, keep_blank_values=True)
    qs[key] = [str(value)]
    return urlunsplit((
        parts.scheme, parts.netloc, parts.path,
        urlencode(qs, doseq=True), parts.fragment,
    ))


def query_token_api(api_url: str, timeout: float = 15.0) -> str:
    """调用 get-stream-token 接口，返回 reqserver（不含末尾 type=0 参数）。"""
    # quality=0 请求默认主码流（实测输出 2880x1620 3K）；可用环境变量 SC50_QUALITY 覆盖
    api_url = with_url_param(api_url, "quality", os.environ.get("SC50_QUALITY", "0"))
    req = urllib.request.Request(api_url, headers={"User-Agent": "okhttp/4.12.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=_SSL_CTX) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    result = data.get("result") or {}
    if data.get("status") != "ok" or result.get("code") != 0 or not result.get("reqserver"):
        raise RuntimeError(
            f"get-stream-token 返回异常: status={data.get('status')}, code={result.get('code')}"
        )
    return result["reqserver"]


def find_adb() -> str | None:
    """按优先级查找 adb 可执行文件，不硬编码任何本地用户路径。"""
    env_adb = os.environ.get("ADB_PATH")
    candidates = [
        env_adb,
        shutil.which("adb"),
        str(BASE_DIR / "platform-tools" / "adb.exe"),
        str(BASE_DIR / "platform-tools" / "adb"),
    ]
    for c in candidates:
        if c and Path(c).exists():
            return c
    return None


def get_adb_serial(adb_path: str) -> str | None:
    try:
        out = subprocess.run(
            [adb_path, "devices"], capture_output=True, text=True, timeout=10
        ).stdout
    except Exception:
        return None
    for line in out.splitlines()[1:]:
        parts = line.strip().split("\t")
        if len(parts) == 2 and parts[1] == "device":
            return parts[0]
    return None


def _extract_candidate_urls(log_text: str, template: str | None) -> list[str]:
    """从 logcat 文本生成候选接口 URL 列表（最新的优先）。"""
    candidates = []
    seen = set()

    # 1) 日志里直接出现的完整 get-stream-token URL（最优先）
    full_urls = re.findall(API_URL_REGEX, log_text)
    for u in reversed(full_urls):
        if u not in seen:
            seen.add(u)
            candidates.append(u)

    # 2) 若有本地模板 URL，用日志中最近出现的 access_token 替换生成候选
    if template:
        tokens = list(dict.fromkeys(re.findall(ACCESS_TOKEN_REGEX, log_text)))
        for tok in reversed(tokens[-20:]):
            u = replace_url_token(template, tok)
            if u not in seen:
                seen.add(u)
                candidates.append(u)
    return candidates


def refresh_via_adb() -> str:
    """通过 ADB 获取可用的接口 URL 并写入 api_url.txt，失败抛出带中文指引的异常。"""
    global _last_adb_attempt
    with _lock:
        adb = find_adb()
        if not adb:
            raise RuntimeError(
                "未找到 adb。请安装 Android Platform-Tools 并加入 PATH，"
                "或将 platform-tools 解压到本项目根目录下（详见 README）。"
            )
        serial = get_adb_serial(adb)
        if not serial:
            raise RuntimeError(
                "未检测到已授权 ADB 的手机。平时观看无需手机；仅当凭证过期时，"
                "请用数据线连接手机、开启 USB 调试并在手机上允许授权后重试。"
            )

        if time.time() - _last_adb_attempt < 20:
            time.sleep(2)
        _last_adb_attempt = time.time()

        template = load_api_url()

        def try_logs(log_text: str) -> str | None:
            for u in _extract_candidate_urls(log_text, template):
                try:
                    query_token_api(u, timeout=10)
                    save_api_url(u)
                    return u
                except Exception:
                    continue
            return None

        # 第一轮：直接查近期日志，不打扰手机
        log_out = subprocess.run(
            [adb, "-s", serial, "logcat", "-d", "-t", "40000"],
            capture_output=True, timeout=30,
        ).stdout.decode("utf-8", errors="ignore")
        found = try_logs(log_out)
        if found:
            return found

        # 第二轮：唤醒官方 App 触发接口请求，最多等待 40 秒
        print("[Token] 正在唤醒手机上的官方 App 以刷新登录凭证（无需手动点击）...", flush=True)
        subprocess.run(
            [adb, "-s", serial, "shell", "monkey", "-p", APP_PACKAGE,
             "-c", "android.intent.category.LAUNCHER", "1"],
            capture_output=True, timeout=15,
        )
        deadline = time.time() + 40
        while time.time() < deadline:
            time.sleep(6)
            log_out = subprocess.run(
                [adb, "-s", serial, "logcat", "-d", "-t", "60000"],
                capture_output=True, timeout=30,
            ).stdout.decode("utf-8", errors="ignore")
            found = try_logs(log_out)
            if found:
                return found

        raise RuntimeError(
            "自动刷新 access_token 超时。请解锁手机手动打开一次官方 App 中对应摄像机的实时画面，"
            "脚本下一轮重试时会自动从日志中抓取新的请求地址。"
        )


def get_stream_url() -> str:
    """返回当前可用的完整 RTSP 流地址（含 type=0）。若本地无凭证或凭证失效，自动走 ADB 刷新。"""
    local_url = load_api_url()
    if local_url:
        try:
            rs = query_token_api(local_url)
            return rs + ("&" if "?" in rs else "?") + "type=0"
        except Exception as exc:
            print(f"[取流] 本地保存的凭证不可用，准备刷新: {exc}", flush=True)

    api_url = refresh_via_adb()
    rs = query_token_api(api_url)
    return rs + ("&" if "?" in rs else "?") + "type=0"
