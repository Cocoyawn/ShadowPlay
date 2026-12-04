"""Read AVFoundation authorization without changing any system permissions.

OpenCV requests access itself but returns immediately on the first request.
Keep that process alive while the user decides, then let it reopen the camera.
Only system libraries are needed; no Objective-C Python package is required.
"""
from __future__ import annotations

import ctypes
from functools import lru_cache
import time

NOT_DETERMINED = 0
RESTRICTED = 1
DENIED = 2
AUTHORIZED = 3

HELP = (
    "macOS：打开「系统设置 → 隐私与安全性 → 摄像头」，允许运行此命令的应用"
    "（Terminal / iTerm / VS Code 等）访问摄像头，然后退出并重新打开该应用再运行命令。"
    "如果列表中没有该应用，请从系统 Terminal 运行同一命令并处理授权弹窗。"
)


@lru_cache(maxsize=1)
def _native_api():
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    av = ctypes.CDLL("/System/Library/Frameworks/AVFoundation.framework/AVFoundation")
    cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    send = ctypes.CFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
        ("objc_msgSend", objc))
    device = objc.objc_getClass(b"AVCaptureDevice")
    selector = objc.sel_registerName(b"authorizationStatusForMediaType:")
    media = ctypes.c_void_p.in_dll(av, "AVMediaTypeVideo").value
    cf.CFRunLoopRunInMode.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_bool]
    cf.CFRunLoopRunInMode.restype = ctypes.c_int32
    mode = ctypes.c_void_p.in_dll(cf, "kCFRunLoopDefaultMode").value
    return send, device, selector, media, cf, mode


def authorization_status() -> int | None:
    """None means the native status could not be read, never permission granted."""
    try:
        send, device, selector, media, _, _ = _native_api()
        return int(send(device, selector, media))
    except (OSError, AttributeError, ValueError):
        return None


def _pump_events() -> None:
    # Let the main run loop deliver the native authorization dialog/callback.
    _, _, _, _, cf, mode = _native_api()
    cf.CFRunLoopRunInMode(mode, 0.1, False)
    time.sleep(0.05)


def wait_for_authorization(timeout: float = 45) -> int | None:
    print("等待 macOS 摄像头授权（最多 45 秒）…请在系统弹窗中选择允许。\n" + HELP, flush=True)
    deadline = time.monotonic() + timeout
    while True:
        status = authorization_status()
        if status != NOT_DETERMINED or time.monotonic() >= deadline:
            return status
        _pump_events()


def permission_error(status: int | None) -> RuntimeError:
    reason = {
        NOT_DETERMINED: "摄像头授权尚未完成，等待已超时。",
        RESTRICTED: "摄像头访问受系统限制，请检查屏幕使用时间或设备管理设置。",
        DENIED: "摄像头权限已被拒绝。",
    }.get(status, "无法读取摄像头授权状态。")
    return RuntimeError(reason + "\n" + HELP)
