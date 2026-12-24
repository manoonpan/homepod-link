"""Listen for Windows Sleep / Wake (WM_POWERBROADCAST) events on a background thread."""

from __future__ import annotations

import logging
import sys
import threading
import time
from typing import Callable

_LOGGER = logging.getLogger(__name__)

WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_POWERBROADCAST = 0x0218
PBT_APMSUSPEND = 0x0004
PBT_APMRESUMESUSPEND = 0x0007
PBT_APMRESUMEAUTOMATIC = 0x0012


class PowerWatcher:
    """Notifies callbacks when Windows suspends (Sleep) and resumes (Wake)."""

    RESUME_DEBOUNCE_SECONDS = 5.0

    def __init__(
        self,
        on_suspend: Callable[[], None],
        on_resume: Callable[[], None],
    ) -> None:
        self._on_suspend = on_suspend
        self._on_resume = on_resume
        self._thread: threading.Thread | None = None
        self._hwnd: int = 0
        self._ready = threading.Event()
        self._last_resume = 0.0

    def start(self) -> None:
        if sys.platform != "win32" or self._thread is not None:
            return
        self._thread = threading.Thread(target=self._run, name="power-watcher", daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)

    def stop(self) -> None:
        thread = self._thread
        if thread is None:
            return
        self._thread = None
        if self._hwnd:
            try:
                import ctypes

                ctypes.windll.user32.PostMessageW(self._hwnd, WM_CLOSE, 0, 0)
            except Exception:
                pass
        if thread is not threading.current_thread():
            thread.join(timeout=3.0)

    def _handle_power(self, wparam: int) -> None:
        if wparam == PBT_APMSUSPEND:
            _LOGGER.info("system suspending; pausing stream")
            try:
                self._on_suspend()
            except Exception:
                _LOGGER.exception("on_suspend callback failed")
        elif wparam in (PBT_APMRESUMEAUTOMATIC, PBT_APMRESUMESUSPEND):
            now = time.monotonic()
            if now - self._last_resume < self.RESUME_DEBOUNCE_SECONDS:
                return
            self._last_resume = now
            _LOGGER.info("system resumed; scheduling reconnect")
            try:
                self._on_resume()
            except Exception:
                _LOGGER.exception("on_resume callback failed")

    def _run(self) -> None:
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32

            LRESULT = ctypes.c_ssize_t
            WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

            kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
            kernel32.GetModuleHandleW.restype = wintypes.HMODULE

            user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.DefWindowProcW.restype = LRESULT
            user32.CreateWindowExW.argtypes = [
                wintypes.DWORD,
                wintypes.LPCWSTR,
                wintypes.LPCWSTR,
                wintypes.DWORD,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.HWND,
                wintypes.HMENU,
                wintypes.HINSTANCE,
                wintypes.LPVOID,
            ]
            user32.CreateWindowExW.restype = wintypes.HWND
            user32.DestroyWindow.argtypes = [wintypes.HWND]
            user32.DestroyWindow.restype = wintypes.BOOL
            user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.PostMessageW.restype = wintypes.BOOL
            user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
            user32.GetMessageW.restype = wintypes.BOOL
            user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
            user32.TranslateMessage.restype = wintypes.BOOL
            user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
            user32.DispatchMessageW.restype = LRESULT

            def wndproc(hwnd: int, msg: int, wparam: int, lparam: int) -> int:
                if msg == WM_POWERBROADCAST:
                    self._handle_power(wparam)
                    return 1
                if msg == WM_CLOSE:
                    user32.DestroyWindow(hwnd)
                    return 0
                if msg == WM_DESTROY:
                    user32.PostQuitMessage(0)
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

            cb = WNDPROC(wndproc)  # keep reference alive for window lifetime

            class WNDCLASSW(ctypes.Structure):
                _fields_ = [
                    ("style", wintypes.UINT),
                    ("lpfnWndProc", WNDPROC),
                    ("cbClsExtra", ctypes.c_int),
                    ("cbWndExtra", ctypes.c_int),
                    ("hInstance", wintypes.HINSTANCE),
                    ("hIcon", wintypes.HICON),
                    ("hCursor", wintypes.HANDLE),
                    ("hbrBackground", wintypes.HBRUSH),
                    ("lpszMenuName", wintypes.LPCWSTR),
                    ("lpszClassName", wintypes.LPCWSTR),
                ]

            hinstance = kernel32.GetModuleHandleW(None)
            class_name = f"HomePodLinkPower_{id(self)}"
            wc = WNDCLASSW()
            wc.lpfnWndProc = cb
            wc.hInstance = hinstance
            wc.lpszClassName = class_name
            user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
            user32.RegisterClassW.restype = wintypes.ATOM
            user32.RegisterClassW(ctypes.byref(wc))

            hwnd = user32.CreateWindowExW(
                0, class_name, "HomePodLinkPower", 0, 0, 0, 0, 0, None, None, hinstance, None
            )
            self._hwnd = hwnd
            self._ready.set()
            if not hwnd:
                return

            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception:
            _LOGGER.debug("power watcher stopped with error", exc_info=True)
        finally:
            self._hwnd = 0
            self._ready.set()
