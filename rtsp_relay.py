"""
rtsp_relay.py
本地明文 RTSP 中转服务：

    FFmpeg / VLC (rtsp://127.0.0.1:18554/sc50)
        -> 本模块自动取新鲜的云端流地址
        -> TLS 连接到云端 RTSP 服务器（默认 8000 端口）
        -> RTP over RTSP (interleaved $ 帧) 双向透传

为什么需要这个中转：
1. 云端端口要求 TLS 连接，明文 RTSP 会被直接 RST。
2. 客户端（如 FFmpeg/OpenCV）直接走 rtsps:// 时，可能遇到系统证书链校验失败或 OPTIONS 响应 CSeq 不匹配。
3. 上游流地址的 crypt 参数有效期短（约 300 秒），每次本地客户端接入时重新申请新地址最稳妥。
"""
from __future__ import annotations

import re
import socket
import ssl
import threading
import time
from urllib.parse import urlsplit

from token_provider import get_stream_url

LISTEN_HOST = "127.0.0.1"
LISTEN_PORT = 18554
STREAM_PATH = "/sc50"
PUBLIC_URL = f"rtsp://{LISTEN_HOST}:{LISTEN_PORT}{STREAM_PATH}"

_TLS_CTX = ssl._create_unverified_context()


def rewrite_client_uri(method: str, uri: str, upstream_rtsp_url: str) -> str:
    """把本地客户端发来的 RTSP 请求 URI 映射为上游云端地址（纯函数，便于单测）。"""
    u_base = upstream_rtsp_url
    u_base_no_q = upstream_rtsp_url.split("?")[0]
    u_netloc = urlsplit(upstream_rtsp_url).netloc
    tm = re.search(r"(trackID=\d+)", uri)

    if method in ("OPTIONS", "DESCRIBE", "PLAY", "PAUSE", "TEARDOWN"):
        return u_base
    if tm:
        return f"{u_base_no_q}/{tm.group(1)}"
    u_path = urlsplit(u_base).path
    return f"rtsp://{u_netloc}{u_path}"


def rewrite_rtsp_response(hdr_str: str, body: bytes, public_url: str, last_cseq: str) -> bytes:
    """重写上游 RTSP 文本响应的 CSeq / Content-Base / SDP a=control 并修正 Content-Length（纯函数）。"""
    new_lines = []
    for line in hdr_str.split("\r\n"):
        low = line.lower()
        if low.startswith("cseq:"):
            line = f"CSeq: {last_cseq}"
        elif low.startswith(("content-base:", "location:")):
            line = f"Content-Base: {public_url}/"
        new_lines.append(line)

    if b"a=control:" in body:
        text = body.decode("utf-8", errors="replace")
        text = re.sub(
            r"a=control:([^\r\n]+)",
            lambda m: f"a=control:{public_url}/{m.group(1).split('/')[-1]}"
            if m.group(1).startswith("trackID") else m.group(0),
            text,
        )
        body = text.encode("utf-8")
        new_lines = [
            re.sub(r"Content-Length:\s*\d+", f"Content-Length: {len(body)}", line, flags=re.I)
            if line.lower().startswith("content-length:") else line
            for line in new_lines
        ]
    return ("\r\n".join(new_lines) + "\r\n\r\n").encode("utf-8") + body


def _safe_close_pair(socks) -> None:
    for s in socks:
        try:
            s.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            s.close()
        except Exception:
            pass


def pipe_client_to_upstream(c_sock, u_sock, upstream_rtsp_url: str, cseq_ref: dict) -> None:
    leftover = b""
    try:
        while True:
            chunk = c_sock.recv(16384)
            if not chunk:
                break
            data = leftover + chunk
            out = bytearray()
            pos = 0
            while pos < len(data):
                # interleaved RTP/RTCP ($ 帧) 原样透传
                if data[pos:pos + 1] == b"$":
                    if pos + 4 > len(data):
                        break
                    ln = int.from_bytes(data[pos + 2:pos + 4], "big")
                    if pos + 4 + ln > len(data):
                        break
                    out.extend(data[pos:pos + 4 + ln])
                    pos += 4 + ln
                    continue

                hdr_end = data.find(b"\r\n\r\n", pos)
                if hdr_end == -1 or hdr_end - pos > 32768:
                    break
                hdr_bytes = data[pos:hdr_end]
                lines = hdr_bytes.decode("utf-8", errors="replace").split("\r\n")
                cl_m = [l for l in lines if l.lower().startswith("content-length:")]
                content_len = int(cl_m[0].split(":")[1].strip()) if cl_m else 0
                if hdr_end + 4 + content_len > len(data):
                    break
                body = data[hdr_end + 4:hdr_end + 4 + content_len]
                pos = hdr_end + 4 + content_len

                req_parts = lines[0].split(" ")
                method = req_parts[0]
                uri = req_parts[1]
                version = req_parts[2] if len(req_parts) > 2 else "RTSP/1.0"
                new_uri = rewrite_client_uri(method, uri, upstream_rtsp_url)
                lines[0] = f"{method} {new_uri} {version}"

                cseq_m = [l for l in lines if l.lower().startswith("cseq:")]
                if cseq_m:
                    cseq_ref["last"] = cseq_m[0].split(":")[1].strip()

                # OPTIONS 与 PAUSE 本地直接应答，绕开上游 CSeq 实现差异
                if method in ("OPTIONS", "PAUSE"):
                    cs = cseq_ref["last"]
                    public_hdr = (
                        "Public: OPTIONS, DESCRIBE, SETUP, PLAY, PAUSE, TEARDOWN\r\n"
                        "Server: SC50-LocalRelay\r\n"
                    ) if method == "OPTIONS" else ""
                    resp = f"RTSP/1.0 200 OK\r\nCSeq: {cs}\r\n{public_hdr}\r\n"
                    try:
                        c_sock.sendall(resp.encode("utf-8"))
                    except Exception:
                        pass
                    continue

                out.extend(("\r\n".join(lines) + "\r\n\r\n").encode("utf-8") + body)

            leftover = b""
            if out:
                u_sock.sendall(bytes(out))
    except Exception:
        pass
    finally:
        _safe_close_pair((u_sock, c_sock))


def pipe_upstream_to_client(c_sock, u_sock, cseq_ref: dict, public_url: str = PUBLIC_URL) -> None:
    rawbuf = b""
    try:
        while True:
            chunk = u_sock.recv(65536)
            if not chunk:
                break
            data = rawbuf + chunk
            out = bytearray()
            pos = 0
            while pos < len(data):
                if data[pos] == 0x24:
                    if pos + 4 > len(data):
                        break
                    ln = int.from_bytes(data[pos + 2:pos + 4], "big")
                    if pos + 4 + ln > len(data):
                        break
                    out.extend(data[pos:pos + 4 + ln])
                    pos += 4 + ln
                else:
                    hdr_end = data.find(b"\r\n\r\n", pos)
                    if hdr_end == -1 or hdr_end - pos > 16384:
                        break
                    hdr_str = data[pos:hdr_end].decode("utf-8", errors="replace")
                    cl_m = re.search(rb"Content-Length:\s*(\d+)", hdr_str.encode("utf-8"), re.I)
                    content_len = int(cl_m.group(1)) if cl_m else 0
                    if hdr_end + 4 + content_len > len(data):
                        break
                    body = data[hdr_end + 4:hdr_end + 4 + content_len]
                    out.extend(rewrite_rtsp_response(
                        hdr_str, body, public_url, cseq_ref.get("last", "1")
                    ))
                    pos = hdr_end + 4 + content_len

            rawbuf = data[pos:]
            if out:
                c_sock.sendall(bytes(out))
    except Exception:
        pass
    finally:
        _safe_close_pair((c_sock, u_sock))


def handle_client(c_sock, addr, public_url: str) -> None:
    u_sock = None
    try:
        u_rtsp = get_stream_url()
        host = urlsplit(u_rtsp).hostname
        port = urlsplit(u_rtsp).port or 8000
        raw_u = socket.create_connection((host, port), timeout=15)
        u_sock = _TLS_CTX.wrap_socket(raw_u, server_hostname=host)
        # 若上游 25 秒无数据，判定为断流并关闭连接，交由上层自动重连
        u_sock.settimeout(25)

        cseq_ref = {"last": "1"}
        t1 = threading.Thread(
            target=pipe_client_to_upstream,
            args=(c_sock, u_sock, u_rtsp, cseq_ref),
            daemon=True,
        )
        t2 = threading.Thread(
            target=pipe_upstream_to_client,
            args=(c_sock, u_sock, cseq_ref, public_url),
            daemon=True,
        )
        t1.start()
        t2.start()
        while t1.is_alive() and t2.is_alive():
            time.sleep(0.5)
    except Exception as exc:
        print(f"[中继] 会话异常: {exc}", flush=True)
    finally:
        _safe_close_pair(tuple(s for s in (u_sock, c_sock) if s is not None))


def run_relay_server(host: str = LISTEN_HOST, port: int = LISTEN_PORT, stream_path: str = STREAM_PATH) -> None:
    public_url = f"rtsp://{host}:{port}{stream_path}"
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind((host, port))
    srv.listen(8)
    print(f"[中继] 本地 RTSP 已就绪: {public_url}", flush=True)
    while True:
        try:
            cs, addr = srv.accept()
            threading.Thread(
                target=handle_client, args=(cs, addr, public_url), daemon=True
            ).start()
        except Exception as exc:
            print(f"[中继] 监听异常: {exc}", flush=True)
            time.sleep(1)
