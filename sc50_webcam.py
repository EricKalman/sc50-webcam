"""
sc50-webcam: 将中兴小兴看看 SC50 变成 Windows 虚拟摄像头（OBS Virtual Camera）的低延迟推流器。

核心设计（防止延迟随时间累积与画面冻结）：
1. FFmpeg 采用低延迟参数（nobuffer / probesize 32 / analyzeduration 0 / passthrough 时间戳），
   避免默认探测缓存与 CFR 重排在管道内囤积旧帧。
2. 后台线程专职持续读空 FFmpeg 输出管道，并用“单槽覆盖”方式只保存最新一帧，旧帧直接丢弃。
3. 主线程固定帧率向虚拟摄像头喂最新帧，短暂抖动或重连时不冻结虚拟摄像头输出。
4. 12 秒看门狗：长时间无新帧时主动重启解码会话，拉取全新流地址重连。
"""
from __future__ import annotations

import argparse
import ctypes
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# 若用户把依赖安装在本地 pydeps 目录也兼容；正常 pip install -r requirements.txt 则直接走全局/虚拟环境
_local_pydeps = BASE_DIR / "pydeps"
if _local_pydeps.is_dir():
    sys.path.insert(0, str(_local_pydeps))

from rtsp_relay import run_relay_server

RES_PRESETS = {
    "3k": (2880, 1620),      # SC50 云端主码流原生分辨率（quality=0 实测输出）
    "1080p": (1920, 1080),   # 标准 1080P（会议软件兼容性最好）
    "720p": (1280, 720),     # 标准 720P（最轻量）
}


def find_ffmpeg() -> str:
    """查找可用的 FFmpeg：优先环境变量，其次 imageio-ffmpeg、本地目录与系统 PATH。"""
    env_ff = os.environ.get("SC50_FFMPEG")
    if env_ff and Path(env_ff).is_file():
        return env_ff
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and Path(exe).is_file():
            return exe
    except Exception:
        pass
    local_ff = BASE_DIR / ("ffmpeg.exe" if os.name == "nt" else "ffmpeg")
    if local_ff.is_file():
        return str(local_ff)
    path_ff = shutil.which("ffmpeg")
    if path_ff:
        return path_ff
    raise RuntimeError(
        "未找到 FFmpeg。请执行 pip install -r requirements.txt（含 imageio-ffmpeg），"
        "或自行安装 FFmpeg 并加入 PATH。"
    )


def build_ffmpeg_cmd(ffmpeg_exe: str, local_rtsp: str, out_w: int, out_h: int) -> list[str]:
    """构造低延迟拉流解码命令（纯函数，便于单元测试）。"""
    cmd = [
        ffmpeg_exe, "-hide_banner", "-loglevel", "error",
        "-rtsp_transport", "tcp",
        "-probesize", "32", "-analyzeduration", "0",
        "-fflags", "nobuffer", "-flags", "low_delay",
        "-avioflags", "direct", "-max_delay", "0", "-reorder_queue_size", "0",
        "-timeout", "8000000",
        "-i", local_rtsp, "-an",
    ]
    # SC50 原生流即为 2880x1620，3K 模式无需缩放，减少 CPU 和延迟
    if (out_w, out_h) != (2880, 1620):
        cmd += ["-vf", f"scale={out_w}:{out_h}:flags=bilinear"]
    cmd += ["-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"]
    return cmd


def obs_virtual_camera_registered() -> bool:
    if os.name != "nt":
        return True
    import winreg
    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Classes\CLSID\{860BB310-5D01-11D0-BD3B-00A0C911CE86}\Instance",
        ) as root:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(root, i)
                    i += 1
                    with winreg.OpenKey(root, sub) as k:
                        name, _ = winreg.QueryValueEx(k, "FriendlyName")
                        if name == "OBS Virtual Camera":
                            return True
                except OSError:
                    return False
    except Exception:
        return False
    return False


def single_instance_guard() -> bool:
    """单实例互斥锁（返回 True 表示已有实例在运行）。仅 Windows 生效。"""
    if os.name != "nt":
        return False
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\SC50_Webcam_OnlyOne")
    return ctypes.windll.kernel32.GetLastError() == 183


def main() -> None:
    parser = argparse.ArgumentParser(description="将中兴 SC50 推流为电脑虚拟摄像头（低延迟实时模式）")
    parser.add_argument("--res", default="3k", choices=list(RES_PRESETS.keys()),
                        help="输出分辨率：3k=2880x1620(默认), 1080p=1920x1080, 720p=1280x720")
    parser.add_argument("--fps", type=int, default=20, help="虚拟摄像头输出帧率（默认 20）")
    parser.add_argument("--port", type=int, default=18554, help="本地 RTSP 中转监听端口（默认 18554）")
    args = parser.parse_args()

    width, height = RES_PRESETS[args.res]
    fps = args.fps
    local_rtsp = f"rtsp://127.0.0.1:{args.port}/sc50"

    # 延迟导入第三方依赖，使 --help 与纯函数单元测试在未安装依赖时也能运行
    global np, pyvirtualcam
    import numpy as np
    import pyvirtualcam

    if single_instance_guard():
        print("检测到推送程序已在运行，无需重复启动。请先关闭旧窗口再重开。")
        try:
            input("按回车退出...")
        except EOFError:
            pass
        return

    if not obs_virtual_camera_registered():
        print("未检测到 OBS Virtual Camera。请先安装官方 OBS Studio（驱动随 OBS 自动注册）。")
        try:
            input("按回车退出...")
        except EOFError:
            pass
        return

    ffmpeg_exe = find_ffmpeg()

    # 启动本地 RTSP-over-TLS 中转线程（每次客户端接入自动申请新鲜流地址）
    threading.Thread(
        target=run_relay_server, kwargs={"port": args.port}, daemon=True
    ).start()

    cam = None
    while cam is None:
        try:
            cam = pyvirtualcam.Camera(
                width=width, height=height, fps=fps,
                fmt=pyvirtualcam.PixelFormat.BGR, backend="obs", print_fps=False,
            )
        except Exception as exc:
            print(f"打开 OBS Virtual Camera 失败（请确认未在 OBS 主程序中开启虚拟摄像头）：{exc}")
            time.sleep(10)

    frame_bytes = cam.width * cam.height * 3
    state = {
        "arr": None, "lock": threading.Lock(), "last_new": time.time(),
        "proc": None, "stop": False, "started": False, "gen": 0,
    }

    def worker() -> None:
        while not state["stop"]:
            state["gen"] += 1
            proc = None
            try:
                cmd = build_ffmpeg_cmd(ffmpeg_exe, local_rtsp, cam.width, cam.height)
                proc = subprocess.Popen(
                    cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                    bufsize=frame_bytes * 2,
                )
                with state["lock"]:
                    state["proc"] = proc
                    state["last_new"] = time.time()

                while not state["stop"]:
                    # 单次 C 层读满整帧；包装为只读 numpy 视图，零拷贝覆盖最新帧槽位
                    raw = proc.stdout.read(frame_bytes)
                    if not raw or len(raw) != frame_bytes:
                        raise RuntimeError("视频流结束")
                    arr = np.frombuffer(raw, dtype=np.uint8).reshape((cam.height, cam.width, 3))
                    with state["lock"]:
                        state["arr"] = arr
                        state["last_new"] = time.time()
                    if not state["started"]:
                        state["started"] = True
                        print(f"[推流] 已连接实时画面：{cam.width}x{cam.height}@{fps}", flush=True)
            except Exception as exc:
                print(f"[推流] 当前会话结束（{exc}），1.5 秒后自动重连...", flush=True)
            finally:
                if proc is not None:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                    try:
                        proc.stdout.close()
                    except Exception:
                        pass
                with state["lock"]:
                    state["proc"] = None
                    state["last_new"] = time.time()
            time.sleep(1.5)

    def watchdog() -> None:
        while not state["stop"]:
            time.sleep(1)
            idle = time.time() - state["last_new"]
            if idle > 12:
                print(f"[看门狗] 已 {int(idle)} 秒无新帧，正在强制重连拉流...", flush=True)
                with state["lock"]:
                    proc = state["proc"]
                if proc is not None:
                    try:
                        proc.kill()
                    except Exception:
                        pass
                state["last_new"] = time.time()

    threading.Thread(target=worker, daemon=True).start()
    threading.Thread(target=watchdog, daemon=True).start()

    print("=" * 58)
    print(" sc50-webcam 正在运行！在会议软件中选择摄像头：OBS Virtual Camera")
    print(f" 分辨率：{cam.width}x{cam.height} @ {fps}fps")
    print(" 提示：虚拟摄像头仅传画面不传声音，麦克风请选电脑/耳机麦克风。")
    print(" 平时运行不需要手机开 App。关闭本窗口即停止。")
    print("=" * 58, flush=True)

    def cleanup(*_) -> None:
        state["stop"] = True
        os._exit(0)
    signal.signal(signal.SIGTERM, cleanup)

    try:
        while True:
            with state["lock"]:
                if state["arr"] is not None:
                    cam.send(state["arr"])
            if state["arr"] is None:
                cam.send(np.zeros((cam.height, cam.width, 3), dtype=np.uint8))
            cam.sleep_until_next_frame()
    except KeyboardInterrupt:
        print("\n正在退出...")
    finally:
        state["stop"] = True
        with state["lock"]:
            if state["proc"] is not None:
                try:
                    state["proc"].kill()
                except Exception:
                    pass
        cam.close()


if __name__ == "__main__":
    main()
