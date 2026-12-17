"""A small slider window for the speaker volume, opened from the tray menu."""

from __future__ import annotations

import queue
import threading
import time
from concurrent.futures import Future
from typing import Any, Callable


def popup_position(pointer: tuple[int, int], size: tuple[int, int], screen: tuple[int, int], margin: int = 12) -> tuple[int, int]:
    """Top-left corner that puts the popup just above the pointer, fully on screen."""
    (px, py), (width, height), (screen_w, screen_h) = pointer, size, screen
    x = px - width // 2
    y = py - height - margin
    if y < margin:  # taskbar at the top: open below the pointer instead
        y = py + margin
    x = max(margin, min(x, screen_w - width - margin))
    y = max(margin, min(y, screen_h - height - margin))
    return x, y


class VolumeSender:
    """Sends volume changes one at a time, skipping values that became outdated.

    Dragging a slider produces many values; the speaker only needs the latest.
    ``send(value)`` must return a concurrent Future.
    """

    def __init__(self, send: Callable[[int], Future]) -> None:
        self._send = send
        self._lock = threading.Lock()
        self._wanted: int | None = None
        self._sent: int | None = None
        self._busy = False

    def request(self, value: int) -> None:
        with self._lock:
            self._wanted = value
            if self._busy:
                return
            self._busy = True
        self._send_wanted()

    def _send_wanted(self) -> None:
        with self._lock:
            value = self._sent = self._wanted
        self._send(value).add_done_callback(self._finished)

    def _finished(self, _: Future) -> None:
        with self._lock:
            if self._wanted == self._sent:
                self._busy = False
                return
        self._send_wanted()


class VolumePopup:
    """Borderless slider window. All methods may be called from any thread.

    It closes itself when the user clicks elsewhere or presses Escape.
    """

    USER_HOLD_SECONDS = 1.0  # ignore volume echoes from the speaker this long after a drag

    def __init__(self, on_change: Callable[[int], None]) -> None:
        self._on_change = on_change
        self._commands: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.visible = threading.Event()
        self.value: int | None = None  # what the slider shows

    # --- thread-safe API ---------------------------------------------------

    def show(self, volume: int) -> None:
        self._post(("show", volume))

    def update(self, volume: int | None) -> None:
        """Reflect the speaker's volume; None (not streaming) closes the popup."""
        if self._thread is not None:
            self._post(("update", volume))

    def simulate_slide(self, volume: int) -> None:
        """Act as if the user dragged the slider (for tests)."""
        self._post(("slide", volume))

    def stop(self) -> None:
        thread = self._thread
        if thread is not None:
            self._post(("stop", None))
            thread.join(timeout=5)

    def _post(self, command: tuple) -> None:
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="volume-popup", daemon=True)
                self._thread.start()
        self._commands.put(command)

    # --- everything below runs on the popup's own thread --------------------

    def _run(self) -> None:
        import gc

        try:
            self._run_window()
        finally:
            self.visible.clear()
            # Tk crashes the process if its objects are freed by another thread,
            # so free what the window left behind here, on the thread that made it.
            gc.collect()

    def _run_window(self) -> None:
        import tkinter as tk
        from tkinter import ttk

        root = tk.Tk()
        root.withdraw()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        scale_factor = root.winfo_fpixels("1i") / 96
        pad = round(12 * scale_factor)

        border = tk.Frame(root, background="#8a8a8a")
        border.pack(fill="both", expand=True)
        body = ttk.Frame(border, padding=pad)
        body.pack(fill="both", expand=True, padx=1, pady=1)
        font = ("Leelawadee UI", 11)
        ttk.Label(body, text="ระดับเสียง HomePod", font=font).grid(row=0, column=0, sticky="w")
        percent = ttk.Label(body, text="", width=5, anchor="e", font=font + ("bold",))
        percent.grid(row=0, column=1, sticky="e")
        # takefocus off: a focused slider gets a dotted frame; keys are bound on the window instead.
        slider = ttk.Scale(
            body, from_=0, to=100, orient="horizontal", length=round(260 * scale_factor), takefocus=False
        )
        slider.grid(row=1, column=0, columnspan=2, pady=(pad // 2, 0))

        last_user_change = 0.0

        def display(volume: int) -> None:
            self.value = volume
            slider.set(volume)
            percent.configure(text=f"{volume}%")

        def user_set(volume: float) -> None:
            nonlocal last_user_change
            volume = max(0, min(100, round(volume)))
            last_user_change = time.monotonic()
            if volume != self.value:
                display(volume)
                self._on_change(volume)

        def from_pointer(event: Any) -> str:
            # Jump straight to where the user clicked or dragged.
            knob = 10 * scale_factor
            usable = max(1.0, slider.winfo_width() - 2 * knob)
            user_set((event.x - knob) / usable * 100)
            return "break"

        def from_wheel(event: Any) -> str:
            user_set((self.value or 0) + (2 if event.delta > 0 else -2))
            return "break"

        def from_key(step: int) -> Callable[[Any], str]:
            def handler(event: Any) -> str:
                user_set((self.value or 0) + step)
                return "break"

            return handler

        def hide(event: Any = None) -> None:
            root.withdraw()
            self.visible.clear()

        def hide_if_focus_left() -> None:
            if self.visible.is_set() and root.focus_displayof() is None:
                hide()

        def show(volume: int) -> None:
            display(volume)
            root.update_idletasks()
            size = (root.winfo_reqwidth(), root.winfo_reqheight())
            screen = (root.winfo_screenwidth(), root.winfo_screenheight())
            x, y = popup_position(root.winfo_pointerxy(), size, screen)
            root.geometry(f"+{x}+{y}")
            root.deiconify()
            root.lift()
            root.focus_force()
            self.visible.set()

        slider.bind("<Button-1>", from_pointer)
        slider.bind("<B1-Motion>", from_pointer)
        root.bind("<MouseWheel>", from_wheel)
        for key, step in (("<Left>", -1), ("<Down>", -1), ("<Right>", 1), ("<Up>", 1)):
            root.bind(key, from_key(step))
        root.bind("<Escape>", hide)
        root.bind("<FocusOut>", lambda event: root.after(100, hide_if_focus_left))

        def pump() -> None:
            try:
                while True:
                    kind, volume = self._commands.get_nowait()
                    if kind == "stop":
                        root.destroy()
                        return
                    if kind == "show":
                        show(volume)
                    elif kind == "slide":
                        user_set(volume)
                    elif kind == "update":
                        if volume is None:
                            hide()
                        elif time.monotonic() - last_user_change > self.USER_HOLD_SECONDS:
                            display(volume)
            except queue.Empty:
                pass
            root.after(40, pump)

        pump()
        root.mainloop()
