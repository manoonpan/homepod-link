"""Quick Settings flyout panel for HomePod Link (Liquid Glass & Win11 Dark themes).

Uses Pillow 2x supersampling for crisp anti-aliased rounded corners, capsule
pill volume sliders, and circular buttons without adding any new dependencies.
Runs on its own Tkinter thread so it never blocks pystray or the asyncio engine.
"""

from __future__ import annotations

from dataclasses import dataclass
import queue
import sys
import threading
import time
from typing import Any, Callable

from .controller import CONNECTING, RECONNECTING, STREAMING
from .i18n import t, ui_font
from .panel_model import MuteMemory, PanelModel, SpeakerCard
from .volume_popup import popup_position

_TRANSPARENT_KEY = "#010203"


def _hex_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), alpha)


@dataclass(frozen=True)
class ThemePalette:
    key: str
    alpha: float
    corner_radius: int
    bg_window: str
    bg_chrome: str
    bg_card: str
    bg_card_active: str
    bg_tile_off: str
    bg_tile_off_hover: str
    bg_accent: str
    bg_accent_hover: str
    border_subtle: str
    border_active: str
    fg_primary: str
    fg_muted: str
    fg_on_accent: str
    fg_dim: str
    track_bg: str
    track_muted: str
    thumb_ring: str
    badge_bg: str


THEMES: dict[str, ThemePalette] = {
    "glass": ThemePalette(
        key="glass",
        alpha=0.94,
        corner_radius=20,
        bg_window="#1d2937",
        bg_chrome="#1d2937",
        bg_card="#2b3a4b",
        bg_card_active="#3e5166",
        bg_tile_off="#2c3b4c",
        bg_tile_off_hover="#394c61",
        bg_accent="#e8f1fa",
        bg_accent_hover="#f5f9fe",
        border_subtle="#50667d",
        border_active="#9db5ce",
        fg_primary="#f8fafc",
        fg_muted="#b7c8da",
        fg_on_accent="#0f172a",
        fg_dim="#7f94aa",
        track_bg="#4c6178",
        track_muted="#73879c",
        thumb_ring="#263546",
        badge_bg="#344659",
    ),
    "dark": ThemePalette(
        key="dark",
        alpha=1.0,
        corner_radius=12,
        bg_window="#271c26",
        bg_chrome="#271c26",
        bg_card="#332632",
        bg_card_active="#3f2c3e",
        bg_tile_off="#382b37",
        bg_tile_off_hover="#473746",
        bg_accent="#e1a6ea",
        bg_accent_hover="#ebbaf2",
        border_subtle="#4e3d4d",
        border_active="#b882c2",
        fg_primary="#f4edf3",
        fg_muted="#bdaab9",
        fg_on_accent="#1f131e",
        fg_dim="#8f7f8e",
        track_bg="#574856",
        track_muted="#7b6c7a",
        thumb_ring="#3f2f3d",
        badge_bg="#453544",
    ),
}

STATUS_COLORS = {
    STREAMING: "#34d364",
    CONNECTING: "#fbbf24",
    RECONNECTING: "#fbbf24",
    "scanning": "#fbbf24",
}
STATUS_IDLE = "#94a3b8"


def _pil_rounded_box(
    w: int,
    h: int,
    radius: int,
    fill: str,
    outline: str | None = None,
    bg: str | None = None,
    outline_width: int = 1,
) -> Any:
    """Render an anti-aliased rounded rectangle at 2x supersampling as PhotoImage."""
    from PIL import Image, ImageDraw, ImageTk

    ss = 2
    W, H = max(2, w * ss), max(2, h * ss)
    R = min(radius * ss, W // 2, H // 2)
    base = _hex_rgba(bg, 255) if bg else (0, 0, 0, 0)
    img = Image.new("RGBA", (W, H), base)
    draw = ImageDraw.Draw(img)
    pad = max(1, outline_width * ss // 2)
    draw.rounded_rectangle(
        (pad, pad, W - 1 - pad, H - 1 - pad),
        radius=R,
        fill=_hex_rgba(fill),
        outline=_hex_rgba(outline) if outline else None,
        width=outline_width * ss if outline else 0,
    )
    return ImageTk.PhotoImage(img.resize((max(1, w), max(1, h)), Image.LANCZOS))


def _pil_airplay_badge(d: int, fill: str, outline: str, glyph: str, bg_parent: str) -> Any:
    """Render a 2x-supersampled circular AirPlay app badge for the panel header."""
    from PIL import Image, ImageDraw, ImageTk

    ss = 2
    D = max(4, d * ss)
    img = Image.new("RGBA", (D, D), _hex_rgba(bg_parent))
    draw = ImageDraw.Draw(img)
    pad = ss
    draw.ellipse((pad, pad, D - 1 - pad, D - 1 - pad), fill=_hex_rgba(fill), outline=_hex_rgba(outline), width=ss)

    # Crisp AirPlay frame + bottom triangle centered inside the circle.
    g_rgba = _hex_rgba(glyph)
    stroke_w = max(2, round(1.8 * ss))
    x1, y1 = round(D * 0.25), round(D * 0.27)
    x2, y2 = round(D * 0.75), round(D * 0.62)
    draw.rounded_rectangle((x1, y1, x2, y2), radius=round(D * 0.08), outline=g_rgba, width=stroke_w)
    # Open the bottom center of the frame for the triangle
    draw.rectangle(
        (round(D * 0.37), round(D * 0.54), round(D * 0.63), round(D * 0.68)),
        fill=_hex_rgba(fill),
    )
    draw.polygon(
        [
            (round(D * 0.50), round(D * 0.53)),
            (round(D * 0.64), round(D * 0.75)),
            (round(D * 0.36), round(D * 0.75)),
        ],
        fill=g_rgba,
    )
    return ImageTk.PhotoImage(img.resize((max(1, d), max(1, d)), Image.LANCZOS))


def _pil_toggle_tile(
    w: int,
    h: int,
    radius: int,
    fill: str,
    outline: str,
    fg: str,
    icon_key: str,
    bg_parent: str,
) -> Any:
    """Render a 2x-supersampled rounded toggle tile with a crisp vector icon on top."""
    from PIL import Image, ImageDraw, ImageTk

    ss = 2
    W, H = max(4, w * ss), max(4, h * ss)
    R = min(radius * ss, W // 2, H // 2)
    img = Image.new("RGBA", (W, H), _hex_rgba(bg_parent))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (ss, ss, W - 1 - ss, H - 1 - ss),
        radius=R,
        fill=_hex_rgba(fill),
        outline=_hex_rgba(outline),
        width=ss,
    )

    color = _hex_rgba(fg)
    cx = W // 2
    cy = round(H * 0.34)
    sw = max(2, round(1.8 * ss))

    if icon_key == "mute_pc":
        # Speaker cone on left + X on right
        draw.polygon(
            [
                (cx - 10 * ss, cy - 3 * ss),
                (cx - 6 * ss, cy - 3 * ss),
                (cx - 2 * ss, cy - 6 * ss),
                (cx - 2 * ss, cy + 6 * ss),
                (cx - 6 * ss, cy + 3 * ss),
                (cx - 10 * ss, cy + 3 * ss),
            ],
            fill=color,
        )
        draw.line((cx + 2 * ss, cy - 4 * ss, cx + 9 * ss, cy + 3 * ss), fill=color, width=sw)
        draw.line((cx + 9 * ss, cy - 4 * ss, cx + 2 * ss, cy + 3 * ss), fill=color, width=sw)
    elif icon_key == "auto_connect":
        # Lightning bolt
        draw.polygon(
            [
                (cx + 1 * ss, cy - 7 * ss),
                (cx - 6 * ss, cy + 1 * ss),
                (cx, cy + 1 * ss),
                (cx - 1 * ss, cy + 7 * ss),
                (cx + 6 * ss, cy - 1 * ss),
                (cx, cy - 1 * ss),
            ],
            fill=color,
        )
    elif icon_key == "autostart":
        # Desktop monitor + stand
        draw.rounded_rectangle(
            (cx - 8 * ss, cy - 6 * ss, cx + 8 * ss, cy + 3 * ss),
            radius=round(2 * ss),
            outline=color,
            width=sw,
        )
        draw.line((cx, cy + 3 * ss, cx, cy + 6 * ss), fill=color, width=sw)
        draw.line((cx - 4 * ss, cy + 6 * ss, cx + 4 * ss, cy + 6 * ss), fill=color, width=sw)

    return ImageTk.PhotoImage(img.resize((max(1, w), max(1, h)), Image.LANCZOS))


def _pil_window_backdrop(w: int, h: int, radius: int, fill: str, outline: str) -> Any:
    """Render the outer window rounded backdrop with crisp continuous 1px border."""
    from PIL import Image, ImageDraw, ImageTk

    W, H = max(4, w), max(4, h)
    # Use transparent colorkey outside the rounded shape (no dark halo on corners).
    img = Image.new("RGB", (W, H), _hex_rgba(_TRANSPARENT_KEY)[:3])
    draw = ImageDraw.Draw(img)
    R = min(radius, W // 2, H // 2)
    draw.rounded_rectangle(
        (0, 0, W - 1, H - 1),
        radius=R,
        fill=_hex_rgba(fill)[:3],
        outline=_hex_rgba(outline)[:3],
        width=1,
    )
    return ImageTk.PhotoImage(img)


def _pil_speaker_pill(
    w: int,
    h: int,
    p: ThemePalette,
    *,
    active: bool,
    streaming: bool,
    pct: int,
    bg_parent: str,
) -> Any:
    """Render a 2x-supersampled iOS Liquid Glass capsule pill speaker slider."""
    from PIL import Image, ImageDraw, ImageTk

    ss = 2
    W, H = max(4, w * ss), max(4, h * ss)
    R = (H - 4) // 2

    # Base layer with parent background so outer edges blend smoothly
    out = Image.new("RGBA", (W, H), _hex_rgba(bg_parent))

    # Capsule mask
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle((2, 2, W - 3, H - 3), radius=R, fill=255)

    # Inside capsule: background + clipped straight-edge volume fill
    inner = Image.new("RGBA", (W, H), _hex_rgba(p.bg_card_active if active else p.bg_card))
    if streaming and pct > 0:
        fill_x = max(4, min(W - 3, round(2 + (W - 5) * pct / 100)))
        ImageDraw.Draw(inner).rectangle((0, 0, fill_x, H), fill=_hex_rgba(p.bg_accent))

    out.paste(inner, (0, 0), mask)

    # Crisp 1px specular outline around the capsule
    draw = ImageDraw.Draw(out)
    draw.rounded_rectangle(
        (2, 2, W - 3, H - 3),
        radius=R,
        outline=_hex_rgba(p.border_active if active else p.border_subtle),
        width=ss,
    )

    # Left speaker glyph
    on_light = streaming and pct >= 28
    cy = H // 2
    ix = round(20 * ss)
    ir = round(7.5 * ss)
    icon_fill = _hex_rgba(p.fg_on_accent if on_light else "#dbe7f3")
    top_fill = _hex_rgba("#ffffff" if on_light else "#1e293b")
    draw.rounded_rectangle((ix - ir, cy - ir, ix + ir, cy + ir), radius=round(5 * ss), fill=icon_fill)
    draw.ellipse((ix - round(3.5 * ss), cy - round(4.5 * ss), ix + round(3.5 * ss), cy - round(1.5 * ss)), fill=top_fill)

    # Right toggle circle (drawn crisply in PIL at 2x supersampling)
    cx = W - round(22 * ss)
    cr = round(11 * ss)
    if active:
        draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), fill=_hex_rgba("#0f172a"))
        if streaming:
            # Bold crisp white checkmark
            pts = [
                (cx - round(4.5 * ss), cy + round(0.5 * ss)),
                (cx - round(1.2 * ss), cy + round(4.0 * ss)),
                (cx + round(5.2 * ss), cy - round(3.8 * ss)),
            ]
            draw.line(pts, fill=_hex_rgba("#ffffff"), width=round(2.3 * ss), joint="curve")
        else:
            # Connecting / reconnecting: three small dots
            dot_r = round(1.4 * ss)
            for dx in (-4, 0, 4):
                dxp = cx + round(dx * ss)
                draw.ellipse((dxp - dot_r, cy - dot_r, dxp + dot_r, cy + dot_r), fill=_hex_rgba("#fbbf24"))
    else:
        # Clean empty hollow circle
        draw.ellipse((cx - cr, cy - cr, cx + cr, cy + cr), outline=_hex_rgba("#e2e8f0"), width=round(1.9 * ss))

    return ImageTk.PhotoImage(out.resize((max(1, w), max(1, h)), Image.LANCZOS))


def _pil_segmented_pill(w: int, h: int, p: ThemePalette, active_index: int, count: int) -> Any:
    """Render a 2x-supersampled capsule segmented control."""
    from PIL import Image, ImageDraw, ImageTk

    ss = 2
    W, H = max(4, w * ss), max(4, h * ss)
    R = (H - 4) // 2
    img = Image.new("RGBA", (W, H), _hex_rgba(p.bg_window))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle(
        (2, 2, W - 3, H - 3),
        radius=R,
        fill=_hex_rgba(p.bg_card),
        outline=_hex_rgba(p.border_subtle),
        width=ss,
    )
    if 0 <= active_index < count:
        slot = (W - 8) / count
        x1 = round(4 + active_index * slot)
        x2 = round(4 + (active_index + 1) * slot)
        draw.rounded_rectangle(
            (x1 + 2, 5, x2 - 2, H - 6),
            radius=max(2, (H - 12) // 2),
            fill=_hex_rgba(p.bg_accent),
        )
    return ImageTk.PhotoImage(img.resize((max(1, w), max(1, h)), Image.LANCZOS))


def _work_area(root: Any) -> tuple[int, int, int, int]:
    """Return usable desktop rect (left, top, right, bottom), excluding the taskbar."""
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes

            rect = wintypes.RECT()
            # SPI_GETWORKAREA = 0x0030
            if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                return rect.left, rect.top, rect.right, rect.bottom
        except Exception:
            pass
    return 0, 0, root.winfo_screenwidth(), max(100, root.winfo_screenheight() - 48)


def _bind_hover(widget: Any, normal_bg: str, hover_bg: str) -> None:
    widget.bind("<Enter>", lambda _e: widget.configure(bg=hover_bg))
    widget.bind("<Leave>", lambda _e: widget.configure(bg=normal_bg))


def _bind_click_tree(widget: Any, callback: Callable[[], None]) -> None:
    widget.bind("<Button-1>", lambda _e: callback())
    for child in widget.winfo_children():
        _bind_click_tree(child, callback)


class ControlPanel:
    """Borderless Win11/iOS-style flyout panel. All public methods are thread-safe."""

    USER_HOLD_SECONDS = 1.0

    def __init__(
        self,
        on_action: Callable[[tuple], None],
        on_volume: Callable[[int], None],
        version: str = "0.2.1",
        author: str = "autonuk",
    ) -> None:
        self._on_action = on_action
        self._on_volume = on_volume
        self._version = version
        self._author = author
        self._commands: queue.Queue = queue.Queue()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self.visible = threading.Event()
        self.view: str = "main"
        self.theme: str = "glass"
        self.volume: int | None = None
        self._mute_memory = MuteMemory()

    # --- thread-safe API ---------------------------------------------------

    def show(self, model: PanelModel) -> None:
        self._post(("show", model))

    def toggle(self, model: PanelModel) -> None:
        self._post(("toggle", model))

    def hide(self) -> None:
        if self._thread is not None:
            self._post(("hide", None))

    def update(self, model: PanelModel) -> None:
        if self._thread is not None:
            self._post(("update", model))

    def set_view(self, view: str) -> None:
        self._post(("view", view))

    def simulate_slide(self, volume: int) -> None:
        self._post(("slide", volume))

    def simulate_mute_toggle(self) -> None:
        self._post(("mute_toggle", None))

    def stop(self) -> None:
        thread = self._thread
        if thread is not None:
            self._post(("stop", None))
            if thread is not threading.current_thread():
                thread.join(timeout=5)

    def _post(self, command: tuple) -> None:
        with self._lock:
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="control-panel", daemon=True)
                self._thread.start()
        self._commands.put(command)

    # --- Tk thread ---------------------------------------------------------

    def _run(self) -> None:
        import gc

        try:
            self._run_window()
        finally:
            self.visible.clear()
            gc.collect()

    def _run_window(self) -> None:
        import tkinter as tk

        root = tk.Tk()
        root.withdraw()
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=_TRANSPARENT_KEY)
        if sys.platform == "win32":
            try:
                root.attributes("-transparentcolor", _TRANSPARENT_KEY)
            except Exception:
                pass

        scale = root.winfo_fpixels("1i") / 96.0
        px = lambda n: max(1, round(n * scale))

        font_icon = ("Segoe UI Symbol", 10)
        panel_width = px(376)
        min_height = px(332)

        pal = THEMES["glass"]

        # Full-window canvas renders the crisp rounded outer border + background.
        bg_canvas = tk.Canvas(root, bg=_TRANSPARENT_KEY, highlightthickness=0, bd=0)
        bg_canvas.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        inset = px(8)
        outer = tk.Frame(root, bg=pal.bg_window, width=panel_width - 2 * inset)
        outer.pack(fill="both", expand=True, padx=inset, pady=inset)

        # --- Header ---
        header = tk.Frame(outer, bg=pal.bg_window, padx=px(8), pady=px(6))
        header.pack(fill="x")

        title_wrap = tk.Frame(header, bg=pal.bg_window)
        title_wrap.pack(side="left")

        badge_d = px(26)
        badge = tk.Canvas(title_wrap, width=badge_d, height=badge_d, bg=pal.bg_window, highlightthickness=0)
        badge.pack(side="left", padx=(0, px(8)))
        title_lbl = tk.Label(
            title_wrap, text="HomePod Link", bg=pal.bg_window, fg=pal.fg_primary, font=("Leelawadee UI", 10, "bold")
        )
        title_lbl.pack(side="left")

        header_btns = tk.Frame(header, bg=pal.bg_window)
        header_btns.pack(side="right")

        state_box: dict[str, Any] = {
            "model": None,
            "palette": pal,
            "last_user_vol": 0.0,
            "slider_redraw": None,
            "backdrop_photo": None,
        }

        def fire(action: tuple) -> None:
            self._on_action(action)

        def make_circle_btn(parent_frame: tk.Frame, text: str, cmd: Callable[[], None]) -> dict[str, Any]:
            d = px(28)
            c = tk.Canvas(parent_frame, width=d, height=d, bg=pal.bg_window, highlightthickness=0, cursor="hand2")
            c.pack(side="left", padx=(px(5), 0))
            state_d: dict[str, Any] = {
                "canvas": c,
                "bg_parent": pal.bg_window,
                "bg": pal.bg_tile_off,
                "hover": pal.bg_tile_off_hover,
                "fg": pal.fg_primary,
                "outline": pal.border_subtle,
                "text": text,
                "hovered": False,
                "photo": None,
            }

            def draw_btn() -> None:
                c.delete("all")
                fill = state_d["hover"] if state_d["hovered"] else state_d["bg"]
                photo = _pil_rounded_box(d, d, d // 2, fill, state_d["outline"], bg=state_d["bg_parent"])
                state_d["photo"] = photo
                c.create_image(0, 0, anchor="nw", image=photo)
                c.create_text(d / 2, d / 2, text=state_d["text"], fill=state_d["fg"], font=font_icon)

            state_d["draw"] = draw_btn
            c.bind("<Button-1>", lambda _e: cmd())
            c.bind("<Enter>", lambda _e: (state_d.__setitem__("hovered", True), draw_btn()))
            c.bind("<Leave>", lambda _e: (state_d.__setitem__("hovered", False), draw_btn()))
            draw_btn()
            return state_d

        def make_pill_btn(
            parent_frame: tk.Frame,
            text: str,
            bg_parent: str,
            fill_bg: str,
            hover_bg: str,
            fg: str,
            outline: str,
            font: tuple,
            cmd: Callable[[], None],
            height_px: int = 32,
            width_px: int | None = None,
        ) -> tk.Canvas:
            h = px(height_px)
            c = tk.Canvas(
                parent_frame,
                height=h,
                width=px(width_px) if width_px else px(96),
                bg=bg_parent,
                highlightthickness=0,
                cursor="hand2",
            )
            hovered = {"on": False}

            def draw_p(_e: Any = None) -> None:
                if not c.winfo_exists():
                    return
                c.delete("all")
                w = max(c.winfo_width(), px(width_px) if width_px else px(80))
                ch = max(c.winfo_height(), h)
                photo = _pil_rounded_box(
                    w, ch, ch // 2, hover_bg if hovered["on"] else fill_bg, outline, bg=bg_parent
                )
                c._photo = photo  # type: ignore[attr-defined]
                c.create_image(0, 0, anchor="nw", image=photo)
                c.create_text(w / 2, ch / 2, text=text, fill=fg, font=font)

            c.bind("<Button-1>", lambda _e: cmd())
            c.bind("<Enter>", lambda _e: (hovered.__setitem__("on", True), draw_p()))
            c.bind("<Leave>", lambda _e: (hovered.__setitem__("on", False), draw_p()))
            c.bind("<Configure>", draw_p)
            draw_p()
            return c

        def switch_view(target: str) -> None:
            self.view = target
            render()
            reposition_if_visible()

        btn_scan = make_circle_btn(header_btns, "↻", lambda: fire(("scan",)))
        btn_settings = make_circle_btn(header_btns, "⚙", lambda: switch_view("settings" if self.view == "main" else "main"))
        btn_quit = make_circle_btn(header_btns, "⏻", lambda: fire(("quit",)))

        div_top = tk.Frame(outer, bg=pal.border_subtle, height=1)
        div_top.pack(fill="x", padx=px(8))

        # --- Body container ---
        body = tk.Frame(outer, bg=pal.bg_window, width=panel_width - 2 * inset)
        body.pack(fill="both", expand=True)

        # --- Footer ---
        div_bot = tk.Frame(outer, bg=pal.border_subtle, height=1)
        div_bot.pack(fill="x", padx=px(8))
        footer = tk.Frame(outer, bg=pal.bg_window, padx=px(8), pady=px(6))
        footer.pack(fill="x")

        status_dot = tk.Label(footer, text="●", bg=pal.bg_window, fg=STATUS_IDLE, font=("Leelawadee UI", 8))
        status_dot.pack(side="left", padx=(0, px(6)))
        status_lbl = tk.Label(
            footer, text="", bg=pal.bg_window, fg=pal.fg_muted, font=("Leelawadee UI", 8), anchor="w"
        )
        status_lbl.pack(side="left", fill="x", expand=True)
        ver_lbl = tk.Label(
            footer, text=f"v{self._version}", bg=pal.bg_window, fg=pal.fg_dim, font=("Leelawadee UI", 8)
        )
        ver_lbl.pack(side="right")

        def fonts_for(lang: str) -> tuple[tuple, tuple, tuple, tuple]:
            fam = ui_font(lang)
            return (
                (fam, 10, "bold"),
                (fam, 9),
                (fam, 9, "bold"),
                (fam, 8),
            )

        def user_set_volume(value: float) -> None:
            vol = max(0, min(100, round(value)))
            state_box["last_user_vol"] = time.monotonic()
            self._mute_memory.note(vol)
            if vol != self.volume:
                self.volume = vol
                redraw = state_box["slider_redraw"]
                if redraw is not None:
                    redraw(vol)
                self._on_volume(vol)

        def toggle_mute() -> None:
            target = self._mute_memory.toggle_target(self.volume)
            user_set_volume(target)

        def draw_window_backdrop(w: int, h: int, p: ThemePalette) -> None:
            if w < 10 or h < 10:
                return
            bg_canvas.delete("all")
            photo = _pil_window_backdrop(w, h, px(p.corner_radius), p.bg_window, p.border_subtle)
            state_box["backdrop_photo"] = photo
            bg_canvas.create_image(0, 0, anchor="nw", image=photo)

        bg_canvas.bind(
            "<Configure>",
            lambda e: draw_window_backdrop(e.width, e.height, state_box["palette"]),
        )

        # --- Liquid Glass Capsule Pill Speaker Slider ---

        def build_glass_speaker_pill(parent: tk.Frame, card: SpeakerCard, p: ThemePalette, lang: str) -> None:
            _ft, _fb, font_bold, font_small = fonts_for(lang)
            pill_h = px(48)
            canvas = tk.Canvas(
                parent,
                bg=p.bg_window,
                height=pill_h,
                highlightthickness=0,
                cursor="sb_h_double_arrow" if card.streaming else "hand2",
            )
            canvas.pack(fill="x", pady=(0, px(7)))

            shown_vol = (self.volume if self.volume is not None else (card.volume or 0)) if card.streaming else 0
            if card.streaming:
                self.volume = shown_vol
                self._mute_memory.note(shown_vol)

            def draw_pill(vol_override: int | None = None) -> None:
                if not canvas.winfo_exists():
                    return
                canvas.delete("all")
                w = max(canvas.winfo_width(), px(320))
                h = max(canvas.winfo_height(), pill_h)
                pct = shown_vol if vol_override is None else vol_override

                photo = _pil_speaker_pill(
                    w, h, p, active=card.active, streaming=card.streaming, pct=pct, bg_parent=p.bg_window
                )
                canvas._photo = photo  # type: ignore[attr-defined]
                canvas.create_image(0, 0, anchor="nw", image=photo)

                on_light = card.streaming and pct >= 28
                text_fg = p.fg_on_accent if on_light else p.fg_primary
                sub_fg = "#334155" if on_light else p.fg_muted
                cy = h / 2

                name_x = px(36)
                if card.streaming:
                    label_text = f"{card.name}   {pct}%"
                elif card.busy:
                    label_text = f"{card.name} · {card.subtitle}"
                else:
                    label_text = card.name

                sub_parts = [part for part in (card.address, card.model_badge) if part]
                sub_text = " · ".join(sub_parts)
                if sub_text:
                    canvas.create_text(
                        name_x, cy - px(7), text=label_text, fill=text_fg, font=font_bold, anchor="w"
                    )
                    canvas.create_text(
                        name_x, cy + px(8), text=sub_text, fill=sub_fg, font=font_small, anchor="w"
                    )
                else:
                    canvas.create_text(name_x, cy, text=label_text, fill=text_fg, font=font_bold, anchor="w")

            def on_click(event: Any) -> str:
                w = max(canvas.winfo_width(), px(320))
                if not card.streaming or event.x >= w - px(40):
                    fire(card.action)
                    return "break"
                pad_x = px(10)
                usable = max(1.0, w - px(44) - pad_x)
                user_set_volume((event.x - pad_x) / usable * 100)
                return "break"

            def on_drag(event: Any) -> str:
                if not card.streaming:
                    return "break"
                w = max(canvas.winfo_width(), px(320))
                pad_x = px(10)
                usable = max(1.0, w - px(44) - pad_x)
                user_set_volume((event.x - pad_x) / usable * 100)
                return "break"

            def on_wheel(event: Any) -> str:
                if card.streaming:
                    user_set_volume((self.volume or 0) + (2 if event.delta > 0 else -2))
                return "break"

            canvas.bind("<Button-1>", on_click)
            canvas.bind("<B1-Motion>", on_drag)
            canvas.bind("<MouseWheel>", on_wheel)
            canvas.bind("<Configure>", lambda _e: draw_pill(self.volume if card.streaming else 0))

            if card.streaming:
                state_box["slider_redraw"] = draw_pill
            draw_pill(shown_vol)

        # --- Classic Win11 Dark Speaker Card ---

        def draw_classic_slider(canvas: tk.Canvas, p: ThemePalette, volume: int, muted: bool) -> None:
            canvas.delete("all")
            w = max(canvas.winfo_width(), px(180))
            h = max(canvas.winfo_height(), px(22))
            cy = h // 2
            pad_x = px(9)
            track_h = px(4)
            usable = max(1, w - 2 * pad_x)
            pct = 0 if muted else max(0, min(100, volume))
            knob_x = pad_x + round(usable * pct / 100)

            canvas.create_line(pad_x, cy, w - pad_x, cy, fill=p.track_bg, width=track_h, capstyle="round")
            if knob_x > pad_x:
                fill_color = p.track_muted if muted else p.bg_accent
                canvas.create_line(pad_x, cy, knob_x, cy, fill=fill_color, width=track_h, capstyle="round")
            r_outer = px(7)
            r_inner = px(4)
            canvas.create_oval(
                knob_x - r_outer, cy - r_outer, knob_x + r_outer, cy + r_outer, fill=p.thumb_ring, outline=""
            )
            canvas.create_oval(
                knob_x - r_inner,
                cy - r_inner,
                knob_x + r_inner,
                cy + r_inner,
                fill=p.track_muted if muted else p.bg_accent,
                outline="",
            )

        def build_dark_speaker_card(parent: tk.Frame, card: SpeakerCard, p: ThemePalette, lang: str) -> None:
            _ft, font_body, font_bold, font_small = fonts_for(lang)
            card_bg = p.bg_card_active if card.active else p.bg_card
            border_color = p.border_active if card.active else p.border_subtle
            box = tk.Frame(
                parent,
                bg=card_bg,
                highlightthickness=1,
                highlightbackground=border_color,
                padx=px(10),
                pady=px(8),
            )
            box.pack(fill="x", pady=(0, px(8)))

            top = tk.Frame(box, bg=card_bg)
            top.pack(fill="x")

            icon_bg = "#523851" if card.active else "#423341"
            icon_fg = p.bg_accent if card.active else p.fg_primary
            tk.Label(
                top,
                text="🔊" if card.streaming else "🔈",
                bg=icon_bg,
                fg=icon_fg,
                font=font_icon,
                width=3,
                pady=px(4),
            ).pack(side="left", padx=(0, px(9)))

            info = tk.Frame(top, bg=card_bg)
            info.pack(side="left", fill="x", expand=True)

            name_row = tk.Frame(info, bg=card_bg)
            name_row.pack(fill="x")
            tk.Label(name_row, text=card.name, bg=card_bg, fg=p.fg_primary, font=font_bold, anchor="w").pack(
                side="left"
            )
            tk.Label(
                name_row,
                text=card.model_badge,
                bg=p.badge_bg,
                fg=p.fg_muted,
                font=font_small,
                padx=px(5),
            ).pack(side="left", padx=(px(6), 0))

            sub_line = f"{card.subtitle} · {card.address}" if card.address else card.subtitle
            tk.Label(info, text=sub_line, bg=card_bg, fg=p.fg_muted, font=font_small, anchor="w").pack(fill="x")

            play_bg = p.bg_accent if card.active else p.bg_tile_off
            play_hover = p.bg_accent_hover if card.active else p.bg_tile_off_hover
            play_fg = p.fg_on_accent if card.active else p.fg_primary
            play_symbol = "■" if card.active else "▶"
            play_btn = tk.Label(
                top,
                text=play_symbol,
                bg=play_bg,
                fg=play_fg,
                font=font_body,
                width=3,
                pady=px(4),
                cursor="hand2",
            )
            play_btn.pack(side="right", padx=(px(8), 0))
            play_btn.bind("<Button-1>", lambda _e, act=card.action: fire(act))
            _bind_hover(play_btn, play_bg, play_hover)

            if card.streaming:
                tk.Frame(box, bg=p.border_subtle, height=1).pack(fill="x", pady=(px(8), px(6)))
                vol_row = tk.Frame(box, bg=card_bg)
                vol_row.pack(fill="x")

                shown_vol = self.volume if self.volume is not None else (card.volume or 0)
                self.volume = shown_vol
                self._mute_memory.note(shown_vol)
                is_muted = shown_vol == 0

                canvas = tk.Canvas(
                    vol_row,
                    bg=card_bg,
                    height=px(22),
                    width=px(195),
                    highlightthickness=0,
                    cursor="hand2",
                )
                canvas.pack(side="left", fill="x", expand=True)

                pct_lbl = tk.Label(
                    vol_row,
                    text=f"{shown_vol}%",
                    bg=card_bg,
                    fg=p.fg_primary,
                    font=font_bold,
                    width=4,
                    anchor="e",
                )
                pct_lbl.pack(side="left", padx=(px(4), px(6)))

                mute_bg = p.bg_accent if is_muted else p.bg_tile_off
                mute_hover = p.bg_accent_hover if is_muted else p.bg_tile_off_hover
                mute_fg = p.fg_on_accent if is_muted else p.fg_primary
                mute_btn = tk.Label(
                    vol_row,
                    text=t("muted", lang) if is_muted else t("mute", lang),
                    bg=mute_bg,
                    fg=mute_fg,
                    font=font_small,
                    padx=px(8),
                    pady=px(3),
                    cursor="hand2",
                )
                mute_btn.pack(side="right")
                mute_btn.bind("<Button-1>", lambda _e: toggle_mute())
                _bind_hover(mute_btn, mute_bg, mute_hover)

                def redraw_classic(vol: int, c: tk.Canvas = canvas, lbl: tk.Label = pct_lbl) -> None:
                    if c.winfo_exists():
                        draw_classic_slider(c, p, vol, vol == 0)
                    if lbl.winfo_exists():
                        lbl.configure(text=f"{vol}%")

                def on_pointer(event: Any, c: tk.Canvas = canvas) -> str:
                    pad_x = px(9)
                    usable = max(1.0, c.winfo_width() - 2 * pad_x)
                    user_set_volume((event.x - pad_x) / usable * 100)
                    return "break"

                def on_wheel(event: Any) -> str:
                    user_set_volume((self.volume or 0) + (2 if event.delta > 0 else -2))
                    return "break"

                canvas.bind("<Button-1>", on_pointer)
                canvas.bind("<B1-Motion>", on_pointer)
                canvas.bind("<MouseWheel>", on_wheel)
                canvas.bind("<Configure>", lambda _e: redraw_classic(self.volume or 0))

                state_box["slider_redraw"] = redraw_classic
                redraw_classic(shown_vol)

        def render_main(model: PanelModel, p: ThemePalette) -> None:
            lang = model.language
            _ft, font_body, font_bold, font_small = fonts_for(lang)
            wrap = tk.Frame(body, bg=p.bg_window, padx=px(8), pady=px(8))
            wrap.pack(fill="both", expand=True)

            if model.cards:
                for card in model.cards:
                    if p.key == "glass":
                        build_glass_speaker_pill(wrap, card, p, lang)
                    else:
                        build_dark_speaker_card(wrap, card, p, lang)
            else:
                empty = tk.Frame(
                    wrap,
                    bg=p.bg_card,
                    highlightthickness=1,
                    highlightbackground=p.border_subtle,
                    padx=px(12),
                    pady=px(14),
                )
                empty.pack(fill="x", pady=(0, px(8)))
                msg = t("status_scanning", lang) if model.scanning else t("no_speakers", lang)
                tk.Label(empty, text=msg, bg=p.bg_card, fg=p.fg_muted, font=font_body).pack()
                if not model.scanning:
                    rescan = make_pill_btn(
                        empty,
                        text=t("rescan", lang),
                        bg_parent=p.bg_card,
                        fill_bg=p.bg_accent,
                        hover_bg=p.bg_accent_hover,
                        fg=p.fg_on_accent,
                        outline=p.border_active,
                        font=font_bold,
                        cmd=lambda: fire(("scan",)),
                        height_px=28,
                        width_px=120,
                    )
                    rescan.pack(pady=(px(8), 0))

            # Bottom-anchored controls container (Latency + Quick Toggles sit cleanly at bottom)
            controls = tk.Frame(wrap, bg=p.bg_window)
            controls.pack(side="bottom", fill="x", pady=(px(6), 0))

            # Latency mode selector
            lat_row = tk.Frame(controls, bg=p.bg_window)
            lat_row.pack(fill="x", pady=(0, px(8)))
            tk.Label(lat_row, text=t("latency_label", lang), bg=p.bg_window, fg=p.fg_muted, font=font_small).pack(
                side="left"
            )

            if p.key == "glass":
                seg_w = px(222)
                seg_h = px(28)
                seg_canvas = tk.Canvas(
                    lat_row, width=seg_w, height=seg_h, bg=p.bg_window, highlightthickness=0, cursor="hand2"
                )
                seg_canvas.pack(side="right")

                opts = model.latency_options
                active_idx = next((i for i, o in enumerate(opts) if o.active), 0)
                photo = _pil_segmented_pill(seg_w, seg_h, p, active_idx, len(opts))
                seg_canvas._photo = photo  # type: ignore[attr-defined]
                seg_canvas.create_image(0, 0, anchor="nw", image=photo)
                slot_w = (seg_w - 4) / len(opts)
                for i, opt in enumerate(opts):
                    cx = 2 + (i + 0.5) * slot_w
                    seg_canvas.create_text(
                        cx,
                        seg_h / 2,
                        text=opt.label,
                        fill=p.fg_on_accent if opt.active else p.fg_muted,
                        font=font_bold if opt.active else font_small,
                    )

                def on_seg_click(event: Any, options=opts) -> None:
                    idx = max(0, min(len(options) - 1, int(event.x / (seg_w / len(options)))))
                    fire(options[idx].action)

                seg_canvas.bind("<Button-1>", on_seg_click)
            else:
                seg_box = tk.Frame(
                    lat_row,
                    bg=p.bg_chrome,
                    highlightthickness=1,
                    highlightbackground=p.border_subtle,
                    padx=px(2),
                    pady=px(2),
                )
                seg_box.pack(side="right")

                for opt in model.latency_options:
                    seg_bg = p.bg_accent if opt.active else p.bg_chrome
                    seg_hover = p.bg_accent_hover if opt.active else p.bg_tile_off_hover
                    seg_fg = p.fg_on_accent if opt.active else p.fg_muted
                    seg_font = font_bold if opt.active else font_small
                    seg = tk.Label(
                        seg_box,
                        text=opt.label,
                        bg=seg_bg,
                        fg=seg_fg,
                        font=seg_font,
                        padx=px(7),
                        pady=px(2),
                        cursor="hand2",
                    )
                    seg.pack(side="left", padx=px(1))
                    seg.bind("<Button-1>", lambda _e, act=opt.action: fire(act))
                    _bind_hover(seg, seg_bg, seg_hover)

            # Quick toggle tiles (3 columns — PIL anti-aliased pills in glass theme)
            tk.Frame(controls, bg=p.border_subtle, height=1).pack(fill="x", pady=(0, px(8)))
            tiles_row = tk.Frame(controls, bg=p.bg_window)
            tiles_row.pack(fill="x")

            for idx, tile in enumerate(model.tiles):
                tiles_row.columnconfigure(idx, weight=1, uniform="tile")
                t_bg = p.bg_accent if tile.checked else p.bg_tile_off
                t_hover = p.bg_accent_hover if tile.checked else p.bg_tile_off_hover
                t_fg = p.fg_on_accent if tile.checked else p.fg_primary
                t_border = p.border_active if tile.checked else p.border_subtle
                tile_r = 16 if p.key == "glass" else 8
                tile_h = px(48)

                c = tk.Canvas(
                    tiles_row,
                    height=tile_h,
                    width=px(96),
                    bg=p.bg_window,
                    highlightthickness=0,
                    cursor="hand2",
                )
                c.grid(row=0, column=idx, sticky="nsew", padx=(0 if idx == 0 else px(5), 0))
                hovered = {"on": False}

                def draw_tile(
                    _e: Any = None,
                    canvas: tk.Canvas = c,
                    hov: dict = hovered,
                    bg0: str = t_bg,
                    bg1: str = t_hover,
                    fg0: str = t_fg,
                    bd0: str = t_border,
                    r0: int = tile_r,
                    key0: str = tile.key,
                    label0: str = tile.label,
                ) -> None:
                    if not canvas.winfo_exists():
                        return
                    canvas.delete("all")
                    w = max(canvas.winfo_width(), px(96))
                    h = max(canvas.winfo_height(), tile_h)
                    photo = _pil_toggle_tile(
                        w, h, r0, bg1 if hov["on"] else bg0, bd0, fg0, key0, p.bg_window
                    )
                    canvas._photo = photo  # type: ignore[attr-defined]
                    canvas.create_image(0, 0, anchor="nw", image=photo)
                    canvas.create_text(w / 2, round(h * 0.72), text=label0, fill=fg0, font=font_small)

                c.bind("<Button-1>", lambda _e, act=tile.action: fire(act))
                c.bind("<Enter>", lambda _e, fn=draw_tile, hov=hovered: (hov.__setitem__("on", True), fn()))
                c.bind("<Leave>", lambda _e, fn=draw_tile, hov=hovered: (hov.__setitem__("on", False), fn()))
                c.bind("<Configure>", draw_tile)
                draw_tile()

        def render_settings(model: PanelModel, p: ThemePalette) -> None:
            lang = model.language
            font_title, _fb, font_bold, font_small = fonts_for(lang)
            wrap = tk.Frame(body, bg=p.bg_window, padx=px(8), pady=px(8))
            wrap.pack(fill="both", expand=True)

            nav = tk.Frame(wrap, bg=p.bg_window)
            nav.pack(fill="x", pady=(0, px(8)))
            back_btn = tk.Label(
                nav,
                text="←",
                bg=p.bg_tile_off,
                fg=p.fg_primary,
                font=font_bold,
                width=3,
                pady=px(2),
                cursor="hand2",
            )
            back_btn.pack(side="left", padx=(0, px(8)))
            back_btn.bind("<Button-1>", lambda _e: switch_view("main"))
            _bind_hover(back_btn, p.bg_tile_off, p.bg_tile_off_hover)
            tk.Label(nav, text=t("settings_title", lang), bg=p.bg_window, fg=p.fg_primary, font=font_title).pack(
                side="left"
            )

            # Row: Theme selector (Liquid Glass / Win11 Dark)
            theme_row = tk.Frame(
                wrap,
                bg=p.bg_card,
                highlightthickness=1,
                highlightbackground=p.border_subtle,
                padx=px(10),
                pady=px(7),
            )
            theme_row.pack(fill="x", pady=(0, px(7)))
            tk.Label(theme_row, text=t("theme_label", lang), bg=p.bg_card, fg=p.fg_primary, font=font_bold).pack(
                side="left"
            )
            theme_box = tk.Frame(
                theme_row,
                bg=p.bg_window,
                highlightthickness=1,
                highlightbackground=p.border_subtle,
                padx=px(2),
                pady=px(2),
            )
            theme_box.pack(side="right")
            for opt in model.theme_options:
                opt_bg = p.bg_accent if opt.active else p.bg_window
                opt_hover = p.bg_accent_hover if opt.active else p.bg_tile_off_hover
                opt_fg = p.fg_on_accent if opt.active else p.fg_muted
                opt_btn = tk.Label(
                    theme_box,
                    text=opt.label,
                    bg=opt_bg,
                    fg=opt_fg,
                    font=font_bold if opt.active else font_small,
                    padx=px(7),
                    pady=px(2),
                    cursor="hand2",
                )
                opt_btn.pack(side="left", padx=px(1))
                opt_btn.bind("<Button-1>", lambda _e, act=opt.action: fire(act))
                _bind_hover(opt_btn, opt_bg, opt_hover)

            # Row: Language selector (Thai / English / Chinese)
            lang_row = tk.Frame(
                wrap,
                bg=p.bg_card,
                highlightthickness=1,
                highlightbackground=p.border_subtle,
                padx=px(10),
                pady=px(7),
            )
            lang_row.pack(fill="x", pady=(0, px(7)))
            tk.Label(lang_row, text=t("language_label", lang), bg=p.bg_card, fg=p.fg_primary, font=font_bold).pack(
                side="left"
            )
            lang_box = tk.Frame(
                lang_row,
                bg=p.bg_window,
                highlightthickness=1,
                highlightbackground=p.border_subtle,
                padx=px(2),
                pady=px(2),
            )
            lang_box.pack(side="right")
            for opt in model.language_options:
                opt_bg = p.bg_accent if opt.active else p.bg_window
                opt_hover = p.bg_accent_hover if opt.active else p.bg_tile_off_hover
                opt_fg = p.fg_on_accent if opt.active else p.fg_muted
                opt_font = (ui_font(opt.code), 8, "bold") if opt.active else (ui_font(opt.code), 8)
                opt_btn = tk.Label(
                    lang_box,
                    text=opt.label,
                    bg=opt_bg,
                    fg=opt_fg,
                    font=opt_font,
                    padx=px(7),
                    pady=px(2),
                    cursor="hand2",
                )
                opt_btn.pack(side="left", padx=px(1))
                opt_btn.bind("<Button-1>", lambda _e, act=opt.action: fire(act))
                _bind_hover(opt_btn, opt_bg, opt_hover)

            # Row: Show all AirPlay devices
            row = tk.Frame(
                wrap,
                bg=p.bg_card,
                highlightthickness=1,
                highlightbackground=p.border_subtle,
                padx=px(10),
                pady=px(7),
            )
            row.pack(fill="x", pady=(0, px(7)))
            txt = tk.Frame(row, bg=p.bg_card)
            txt.pack(side="left", fill="x", expand=True)
            tk.Label(txt, text=t("show_all_title", lang), bg=p.bg_card, fg=p.fg_primary, font=font_bold, anchor="w").pack(
                fill="x"
            )
            tk.Label(txt, text=t("show_all_desc", lang), bg=p.bg_card, fg=p.fg_muted, font=font_small, anchor="w").pack(
                fill="x"
            )

            all_on = model.show_all_airplay
            pill_bg = p.bg_accent if all_on else p.bg_tile_off
            pill_fg = p.fg_on_accent if all_on else p.fg_primary
            pill = tk.Label(
                row,
                text=t("on", lang) if all_on else t("off", lang),
                bg=pill_bg,
                fg=pill_fg,
                font=font_bold,
                padx=px(10),
                pady=px(3),
                cursor="hand2",
            )
            pill.pack(side="right", padx=(px(8), 0))
            pill.bind("<Button-1>", lambda _e: fire(("show_all_airplay", not all_on)))
            _bind_hover(pill, pill_bg, p.bg_accent_hover if all_on else p.bg_tile_off_hover)

            # Action buttons: Test Tone + Open Logs
            actions_row = tk.Frame(wrap, bg=p.bg_window)
            actions_row.pack(fill="x")
            actions_row.columnconfigure(0, weight=1, uniform="act")
            actions_row.columnconfigure(1, weight=1, uniform="act")

            tone_bg = p.bg_tile_off if model.can_play_tone else p.bg_card
            tone_fg = p.fg_primary if model.can_play_tone else p.fg_dim
            tone_btn = tk.Label(
                actions_row,
                text=t("test_tone", lang),
                bg=tone_bg,
                fg=tone_fg,
                font=font_bold,
                pady=px(7),
                cursor="hand2" if model.can_play_tone else "arrow",
            )
            tone_btn.grid(row=0, column=0, sticky="nsew", padx=(0, px(4)))
            if model.can_play_tone:
                tone_btn.bind("<Button-1>", lambda _e: fire(("play_tone",)))
                _bind_hover(tone_btn, p.bg_tile_off, p.bg_tile_off_hover)

            logs_btn = tk.Label(
                actions_row,
                text=t("open_logs", lang),
                bg=p.bg_tile_off,
                fg=p.fg_primary,
                font=font_bold,
                pady=px(7),
                cursor="hand2",
            )
            logs_btn.grid(row=0, column=1, sticky="nsew", padx=(px(4), 0))
            logs_btn.bind("<Button-1>", lambda _e: fire(("open_logs",)))
            _bind_hover(logs_btn, p.bg_tile_off, p.bg_tile_off_hover)

            # Row: Check / Install Update
            upd_row = tk.Frame(wrap, bg=p.bg_window)
            upd_row.pack(fill="x", pady=(px(7), 0))
            if model.update_status == "downloading" and model.update_version:
                upd_text = t("downloading_update", lang, version=model.update_version)
                upd_bg, upd_hover, upd_fg, upd_act = p.bg_card, p.bg_card, p.fg_muted, None
            elif model.update_status == "checking":
                upd_text = t("checking_update", lang)
                upd_bg, upd_hover, upd_fg, upd_act = p.bg_card, p.bg_card, p.fg_muted, None
            elif model.update_version:
                upd_text = t("update_available", lang, version=model.update_version)
                upd_bg, upd_hover, upd_fg, upd_act = p.bg_accent, p.bg_accent_hover, p.fg_on_accent, ("install_update",)
            elif model.update_status == "up_to_date":
                upd_text = f"✓ {t('up_to_date', lang)}"
                upd_bg, upd_hover, upd_fg, upd_act = p.bg_tile_off, p.bg_tile_off_hover, p.fg_muted, ("check_update",)
            elif model.update_status == "failed":
                upd_text = t("update_failed", lang)
                upd_bg, upd_hover, upd_fg, upd_act = p.bg_tile_off, p.bg_tile_off_hover, "#fbbf24", ("check_update",)
            else:
                upd_text = t("check_update", lang)
                upd_bg, upd_hover, upd_fg, upd_act = p.bg_tile_off, p.bg_tile_off_hover, p.fg_primary, ("check_update",)

            upd_btn = tk.Label(
                upd_row,
                text=upd_text,
                bg=upd_bg,
                fg=upd_fg,
                font=font_bold,
                pady=px(6),
                cursor="hand2" if upd_act else "arrow",
            )
            upd_btn.pack(fill="x")
            if upd_act is not None:
                upd_btn.bind("<Button-1>", lambda _e, act=upd_act: fire(act))
                _bind_hover(upd_btn, upd_bg, upd_hover)

            if self._author:
                tk.Label(
                    wrap,
                    text=t("credit", lang, version=self._version, author=self._author),
                    bg=p.bg_window,
                    fg=p.fg_dim,
                    font=font_small,
                ).pack(pady=(px(6), 0))

        def apply_chrome_theme(p: ThemePalette, lang: str) -> None:
            font_title, _fb, _fbd, font_small = fonts_for(lang)
            try:
                root.attributes("-alpha", p.alpha)
            except Exception:
                pass
            outer.configure(bg=p.bg_window)
            body.configure(bg=p.bg_window)
            header.configure(bg=p.bg_window)
            title_wrap.configure(bg=p.bg_window)
            header_btns.configure(bg=p.bg_window)
            badge.configure(bg=p.bg_window)
            badge.delete("all")
            badge_photo = _pil_airplay_badge(
                badge_d, p.badge_bg, p.border_subtle, p.fg_primary, p.bg_window
            )
            badge._photo = badge_photo  # type: ignore[attr-defined]
            badge.create_image(0, 0, anchor="nw", image=badge_photo)
            title_lbl.configure(bg=p.bg_window, fg=p.fg_primary, font=font_title)
            div_top.configure(bg=p.border_subtle)
            div_bot.configure(bg=p.border_subtle)
            footer.configure(bg=p.bg_window)
            status_dot.configure(bg=p.bg_window)
            status_lbl.configure(bg=p.bg_window, fg=p.fg_muted, font=font_small)
            ver_lbl.configure(bg=p.bg_window, fg=p.fg_dim, font=font_small)

            for btn_d in (btn_scan, btn_quit):
                btn_d["canvas"].configure(bg=p.bg_window)
                btn_d["bg_parent"] = p.bg_window
                btn_d["bg"] = p.bg_tile_off
                btn_d["hover"] = p.bg_tile_off_hover
                btn_d["fg"] = p.fg_primary
                btn_d["outline"] = p.border_subtle
                btn_d["draw"]()

            btn_settings["canvas"].configure(bg=p.bg_window)
            btn_settings["bg_parent"] = p.bg_window
            if self.view == "settings":
                btn_settings["bg"] = p.bg_accent
                btn_settings["hover"] = p.bg_accent_hover
                btn_settings["fg"] = p.fg_on_accent
                btn_settings["outline"] = p.border_active
            else:
                btn_settings["bg"] = p.bg_tile_off
                btn_settings["hover"] = p.bg_tile_off_hover
                btn_settings["fg"] = p.fg_primary
                btn_settings["outline"] = p.border_subtle
            btn_settings["draw"]()

        def render() -> None:
            model: PanelModel | None = state_box["model"]
            if model is None:
                return
            p = THEMES.get(model.theme, THEMES["glass"])
            self.theme = p.key
            state_box["palette"] = p
            state_box["slider_redraw"] = None
            apply_chrome_theme(p, model.language)

            for child in body.winfo_children():
                child.destroy()

            streaming_card = next((c for c in model.cards if c.streaming), None)
            if streaming_card is None:
                self.volume = None
            elif time.monotonic() - state_box["last_user_vol"] > self.USER_HOLD_SECONDS:
                self.volume = streaming_card.volume

            if self.view == "settings":
                render_settings(model, p)
            else:
                render_main(model, p)

            dot_color = STATUS_COLORS.get(model.status_phase, STATUS_IDLE)
            status_dot.configure(fg=dot_color)
            footer_msg = model.status_text
            if model.update_status == "downloading" and model.update_version:
                footer_msg = t("downloading_update", model.language, version=model.update_version)
            elif model.error and model.status_phase != STREAMING:
                footer_msg = f"{footer_msg} ({model.error})"
            status_lbl.configure(text=footer_msg)

            # Footer right: clickable update badge when a newer version is available
            ver_lbl.unbind("<Button-1>")
            ver_lbl.unbind("<Enter>")
            ver_lbl.unbind("<Leave>")
            if model.update_version and model.update_status != "downloading":
                ver_lbl.configure(
                    text=t("update_badge", model.language, version=model.update_version),
                    bg=p.bg_accent,
                    fg=p.fg_on_accent,
                    padx=px(7),
                    pady=px(1),
                    cursor="hand2",
                )
                ver_lbl.bind("<Button-1>", lambda _e: fire(("install_update",)))
                _bind_hover(ver_lbl, p.bg_accent, p.bg_accent_hover)
            else:
                ver_lbl.configure(
                    text=f"v{self._version}",
                    bg=p.bg_window,
                    fg=p.fg_dim,
                    padx=0,
                    pady=0,
                    cursor="arrow",
                )

        def hide(_event: Any = None) -> None:
            root.withdraw()
            self.visible.clear()
            self.view = "main"

        def hide_if_focus_left() -> None:
            if self.visible.is_set() and root.focus_displayof() is None:
                hide()

        def clamp_to_work_area(x: int, y: int, w: int, h: int, margin: int = 12) -> tuple[int, int]:
            wl, wt, wr, wb = _work_area(root)
            cx = max(wl + margin, min(x, wr - w - margin))
            cy = max(wt + margin, min(y, wb - h - margin))
            return cx, cy

        def show(model: PanelModel) -> None:
            state_box["model"] = model
            self.view = "main"
            render()
            root.update_idletasks()
            w = max(panel_width, root.winfo_reqwidth())
            h = max(min_height, root.winfo_reqheight())
            wl, wt, wr, wb = _work_area(root)
            x, y = popup_position(root.winfo_pointerxy(), (w, h), (wr, wb))
            x, y = clamp_to_work_area(x, y, w, h)
            root.geometry(f"{w}x{h}+{x}+{y}")
            draw_window_backdrop(w, h, state_box["palette"])
            root.deiconify()
            root.lift()
            root.focus_force()
            self.visible.set()

        def reposition_if_visible() -> None:
            if not self.visible.is_set():
                return
            root.update_idletasks()
            w = max(panel_width, root.winfo_reqwidth())
            h = max(min_height, root.winfo_reqheight())
            cur_x, cur_y = clamp_to_work_area(root.winfo_x(), root.winfo_y(), w, h)
            root.geometry(f"{w}x{h}+{cur_x}+{cur_y}")
            draw_window_backdrop(w, h, state_box["palette"])

        root.bind("<Escape>", hide)
        root.bind("<FocusOut>", lambda _e: root.after(120, hide_if_focus_left))

        def pump() -> None:
            try:
                while True:
                    kind, payload = self._commands.get_nowait()
                    if kind == "stop":
                        root.destroy()
                        return
                    if kind == "show":
                        show(payload)
                    elif kind == "toggle":
                        if self.visible.is_set():
                            hide()
                        else:
                            show(payload)
                    elif kind == "hide":
                        hide()
                    elif kind == "view":
                        self.view = payload
                        render()
                        reposition_if_visible()
                    elif kind == "slide":
                        user_set_volume(payload)
                    elif kind == "mute_toggle":
                        toggle_mute()
                    elif kind == "update":
                        state_box["model"] = payload
                        if self.visible.is_set():
                            render()
                            reposition_if_visible()
            except queue.Empty:
                pass
            root.after(40, pump)

        pump()
        root.mainloop()
