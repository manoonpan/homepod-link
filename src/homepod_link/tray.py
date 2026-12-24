"""System tray app: pick a HomePod from the menu to send this PC's sound to it."""

from __future__ import annotations

import atexit
from dataclasses import replace
from importlib.metadata import PackageNotFoundError, version as pkg_version
import logging
import os
from pathlib import Path
import sys
import threading
import webbrowser
from logging.handlers import RotatingFileHandler
from typing import Any, Callable, Iterable

from . import autostart
from .controller import CONNECTING, RECONNECTING, STREAMING, Controller, Engine, State
from .discovery import find_speakers
from .i18n import DEFAULT_LANGUAGE, t
from .menu import SEPARATOR, Item, build_menu, status_text
from .panel import ControlPanel
from .panel_model import PanelModel, build_panel_model
from .pcmute import PcMute
from .power import PowerWatcher
from .settings import app_dir, load_settings, save_settings
from .updater import UpdateInfo, check_for_update, download_installer, launch_installer
from .volume_popup import VolumePopup, VolumeSender

APP_NAME = "HomePod Link"
UPDATE_CHECK_INTERVAL = 6 * 3600  # re-check GitHub Releases every 6 hours
try:
    APP_VERSION = pkg_version("homepod-link")
except PackageNotFoundError:
    APP_VERSION = "0.2.4"
_LOGGER = logging.getLogger(__name__)

ICON_COLORS = {
    STREAMING: (52, 211, 100),
    CONNECTING: (251, 191, 36),
    RECONNECTING: (251, 191, 36),
}
IDLE_COLOR = (130, 130, 130)


def _is_light_taskbar() -> bool:
    """True when Windows uses a light taskbar (so tray glyphs should be dark)."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            light, _ = winreg.QueryValueEx(key, "SystemUsesLightTheme")
            try:
                colored, _ = winreg.QueryValueEx(key, "ColorPrevalence")
            except OSError:
                colored = 0
            return bool(light) and not bool(colored)
    except OSError:
        return False


def _draw_airplay_glyph(image: Any, stroke: tuple[int, int, int, int], width: int = 22) -> None:
    """Draw a crisp AirPlay frame + bottom triangle onto a 256x256 RGBA image."""
    from PIL import ImageDraw

    draw = ImageDraw.Draw(image)
    # Rounded frame with bottom-center cutout for the triangle.
    draw.rounded_rectangle((22, 34, 234, 178), radius=24, outline=stroke, width=width)
    # Clear the bottom-center section so the triangle stands cleanly.
    draw.rectangle((72, 152, 184, 192), fill=(0, 0, 0, 0))
    # Solid upward triangle at bottom center.
    draw.polygon([(128, 142), (186, 214), (70, 214)], fill=stroke)


def make_icon(phase: str, size: int = 64, *, light_taskbar: bool | None = None) -> Any:
    """Crisp Windows 11-style AirPlay tray icon with a phase status dot."""
    from PIL import Image, ImageDraw

    big = 256  # drawn large, then shrunk, so edges stay sharp at 16x16
    light = _is_light_taskbar() if light_taskbar is None else light_taskbar
    base_rgb = (24, 24, 27) if light else (248, 250, 252)
    alpha = 165 if phase not in ICON_COLORS else 255
    stroke = base_rgb + (alpha,)

    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    _draw_airplay_glyph(image, stroke, width=24)

    dot_rgb = ICON_COLORS.get(phase)
    if dot_rgb is not None:
        draw = ImageDraw.Draw(image)
        cx, cy = 200, 200
        # Punch a subtle cutout ring behind the status dot for contrast.
        cutout_r = 52
        draw.ellipse((cx - cutout_r, cy - cutout_r, cx + cutout_r, cy + cutout_r), fill=(0, 0, 0, 0))
        dot_r = 40
        draw.ellipse((cx - dot_r, cy - dot_r, cx + dot_r, cy + dot_r), fill=dot_rgb + (255,))

    return image.resize((size, size), Image.LANCZOS)


def make_app_icon(size: int = 256) -> Any:
    """Rounded app badge icon for .ico (visible on both light and dark backgrounds)."""
    from PIL import Image, ImageDraw

    big = 256
    image = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((12, 12, 244, 244), radius=58, fill=(49, 33, 47, 255), outline=(225, 166, 234, 220), width=8)
    glyph = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    _draw_airplay_glyph(glyph, (248, 250, 252, 255), width=22)
    glyph = glyph.resize((196, 196), Image.LANCZOS)
    image.alpha_composite(glyph, (30, 30))
    return image.resize((size, size), Image.LANCZOS)


def already_running() -> bool:
    """True when another copy of the tray app holds the app's mutex."""
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    already_running.handle = kernel32.CreateMutexW(None, False, "HomePodLinkTray")  # kept for process life
    return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS


def release_instance_lock() -> None:
    """Release the single-instance mutex so an updated installer can proceed."""
    handle = getattr(already_running, "handle", None)
    if handle:
        try:
            import ctypes

            ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle(handle)
            already_running.handle = None
        except Exception:
            pass


def to_pystray_menu(items: Iterable[Item], run: Callable[[tuple], None]) -> Any:
    """Turn the menu model into a pystray menu; ``run`` receives the chosen action."""
    import pystray

    def convert(item: Item) -> Any:
        if item is SEPARATOR:
            return pystray.Menu.SEPARATOR

        # pystray only accepts callbacks with exactly these parameters.
        def on_click(icon: Any, menu_item: Any) -> None:
            run(item.action)

        def is_checked(menu_item: Any) -> bool:
            return bool(item.checked)

        if item.children:
            action: Any = pystray.Menu(*(convert(child) for child in item.children))
        else:
            action = on_click if item.action is not None else None
        return pystray.MenuItem(
            item.label,
            action,
            checked=None if item.checked is None else is_checked,
            radio=item.radio,
            default=item.default,
            enabled=item.enabled,
        )

    return pystray.Menu(*(convert(item) for item in items))


def with_panel_default(items: Iterable[Item], lang: str = DEFAULT_LANGUAGE) -> list[Item]:
    """Prepend the flyout panel as the left-click default while keeping the classic menu."""
    classic = [replace(item, default=False) if item.default else item for item in items]
    return [Item(t("open_panel", lang), action=("open_panel",), default=True), SEPARATOR, *classic]


class TrayApp:
    def __init__(self) -> None:
        import pystray

        self._pystray = pystray
        self._settings_path = app_dir() / "settings.json"
        self.settings = load_settings(self._settings_path)
        self.engine = Engine()
        self._pc_mute = PcMute()
        self.controller = Controller(
            self.settings,
            save=lambda settings: save_settings(settings, self._settings_path),
            on_change=self._on_change,
            find=lambda: find_speakers(homepods_only=not self.settings.show_all_airplay),
            pc_mute=self._pc_mute,
        )
        self._volume_sender = VolumeSender(lambda percent: self.engine.submit(self.controller.set_volume(percent)))
        self.popup = VolumePopup(on_change=self._volume_sender.request)
        self.panel = ControlPanel(on_action=self._do, on_volume=self._volume_sender.request, version=APP_VERSION)
        self._power = PowerWatcher(
            on_suspend=lambda: self.engine.submit(self.controller.suspend()),
            on_resume=lambda: self.engine.submit(self.controller.resume()),
        )
        self._quitting = False
        self._stop_theme_watch = threading.Event()
        self._update_info: UpdateInfo | None = None
        self._update_status: str = ""
        self._autostart = autostart.is_enabled()
        self._shown_phase = self.controller.state.phase
        self._shown_light = _is_light_taskbar()
        self.icon = pystray.Icon(
            "homepod-link",
            make_icon(self._shown_phase, light_taskbar=self._shown_light),
            APP_NAME,
            self._menu(),
        )

    # --- menu & panel ----------------------------------------------------

    def _panel_model(self) -> PanelModel:
        return build_panel_model(
            self.controller.state,
            self.settings,
            self._autostart,
            update_version=self._update_info.version if self._update_info else None,
            update_status=self._update_status,
        )

    def _menu(self) -> Any:
        model = with_panel_default(
            build_menu(self.controller.state, self.settings, self._autostart),
            lang=self.settings.language,
        )
        return to_pystray_menu(model, self._do)

    def _refresh(self) -> None:
        state = self.controller.state
        light = _is_light_taskbar()
        if state.phase != self._shown_phase or light != self._shown_light:
            self._shown_phase = state.phase
            self._shown_light = light
            self.icon.icon = make_icon(state.phase, light_taskbar=light)
        self.icon.title = f"{APP_NAME} - {status_text(state, self.settings.language)}"[:120]
        self.icon.menu = self._menu()
        self.panel.update(self._panel_model())

    def _watch_taskbar_theme(self) -> None:
        """Update the tray icon automatically when Windows switches Dark <-> Light mode."""
        while not self._stop_theme_watch.wait(2.0):
            try:
                light = _is_light_taskbar()
                if light != self._shown_light:
                    self._shown_light = light
                    self.icon.icon = make_icon(self._shown_phase, light_taskbar=light)
            except Exception:
                _LOGGER.exception("could not update tray icon for taskbar theme")

    def _watch_updates(self) -> None:
        """Check GitHub Releases shortly after startup, then every 6 hours."""
        if self._stop_theme_watch.wait(5.0):
            return
        while True:
            try:
                info = check_for_update(APP_VERSION)
                if info is not None and (self._update_info is None or info.version != self._update_info.version):
                    self._update_info = info
                    self._update_status = ""
                    _LOGGER.info("update available: %s", info.tag)
                    self.panel.update(self._panel_model())
            except Exception:
                _LOGGER.debug("periodic update check failed", exc_info=True)
            if self._stop_theme_watch.wait(UPDATE_CHECK_INTERVAL):
                return

    def _check_update_async(self, *, manual: bool = False, delay: float = 0.0) -> None:
        def worker() -> None:
            if delay > 0 and self._stop_theme_watch.wait(delay):
                return
            if manual:
                self._update_status = "checking"
                self.panel.update(self._panel_model())
            try:
                info = check_for_update(APP_VERSION)
                if info is not None:
                    self._update_info = info
                    self._update_status = ""
                    _LOGGER.info("update available: %s", info.tag)
                else:
                    self._update_info = None
                    self._update_status = "up_to_date" if manual else ""
            except Exception:
                _LOGGER.debug("update check failed", exc_info=True)
                if manual:
                    self._update_status = "failed"
            self.panel.update(self._panel_model())

        threading.Thread(target=worker, name="update-check", daemon=True).start()

    def _install_update_async(self) -> None:
        info = self._update_info
        if info is None or self._update_status == "downloading":
            return

        def worker() -> None:
            if not info.installer_url:
                webbrowser.open(info.release_url)
                return
            self._update_status = "downloading"
            self.panel.update(self._panel_model())
            try:
                installer_path = download_installer(info)
            except Exception:
                _LOGGER.exception("could not download installer; opening release page instead")
                self._update_status = ""
                self.panel.update(self._panel_model())
                webbrowser.open(info.release_url)
                return
            self.quit(launch_after=installer_path)

        threading.Thread(target=worker, name="update-download", daemon=True).start()

    def _on_change(self, state: State) -> None:  # called on the engine thread
        try:
            self._refresh()
            self.popup.update(state.volume if state.phase == STREAMING else None)
        except Exception:
            _LOGGER.exception("could not refresh the tray")

    # --- actions ---------------------------------------------------------

    def _do(self, action: tuple) -> None:
        kind, *args = action
        controller = self.controller
        if kind == "open_panel":
            self.panel.toggle(self._panel_model())
        elif kind == "toggle":
            self.engine.submit(controller.toggle(*args))
        elif kind == "scan":
            self.engine.submit(controller.scan())
        elif kind == "volume":
            self.engine.submit(controller.set_volume(*args))
        elif kind == "volume_slider":
            if controller.state.volume is not None:
                self.popup.show(controller.state.volume)
        elif kind == "mute_pc":
            self.engine.submit(controller.set_mute_pc(*args)).add_done_callback(lambda _: self._refresh())
        elif kind == "auto_connect":
            self.engine.submit(controller.set_auto_connect(*args)).add_done_callback(lambda _: self._refresh())
        elif kind == "show_all_airplay":
            self.engine.submit(controller.set_show_all_airplay(*args)).add_done_callback(lambda _: self._refresh())
        elif kind == "latency_mode":
            self.engine.submit(controller.set_latency_mode(*args)).add_done_callback(lambda _: self._refresh())
        elif kind == "language":
            self.engine.submit(controller.set_language(*args)).add_done_callback(lambda _: self._refresh())
        elif kind == "theme":
            self.engine.submit(controller.set_theme(*args)).add_done_callback(lambda _: self._refresh())
        elif kind == "check_update":
            self._check_update_async(manual=True)
        elif kind == "install_update":
            self._install_update_async()
        elif kind == "play_tone":
            self.engine.submit(controller.play_tone()).add_done_callback(lambda _: self._refresh())
        elif kind == "open_logs":
            try:
                folder = app_dir()
                folder.mkdir(parents=True, exist_ok=True)
                os.startfile(str(folder))
            except OSError:
                _LOGGER.exception("could not open the log folder")
        elif kind == "autostart":
            try:
                autostart.set_enabled(*args)
                self._autostart = autostart.is_enabled()
            except OSError:
                _LOGGER.exception("could not change the start-with-Windows setting")
            self._refresh()
        elif kind == "quit":
            self.panel.hide()
            threading.Thread(target=self.quit, name="homepod-quit", daemon=True).start()

    def quit(self, launch_after: Path | None = None) -> None:
        if self._quitting:
            return
        self._quitting = True
        self._stop_theme_watch.set()
        try:
            self.engine.submit(self.controller.shutdown()).result(timeout=3)
        except Exception:
            _LOGGER.exception("shutdown did not finish cleanly")
        self._unmute_at_exit()
        release_instance_lock()
        if launch_after is not None:
            try:
                launch_installer(launch_after)
            except Exception:
                _LOGGER.exception("could not launch downloaded installer")
        for stop_fn in (self._power.stop, self.engine.stop, self.panel.stop, self.popup.stop, self.icon.stop):
            try:
                stop_fn()
            except Exception:
                _LOGGER.exception("cleanup step failed during quit")

    def _unmute_at_exit(self) -> None:
        try:
            self._pc_mute.restore()
        except Exception:
            pass

    def run(self) -> None:
        atexit.register(self._unmute_at_exit)
        self.engine.start()
        self.engine.submit(self.controller.startup())
        self._power.start()
        threading.Thread(target=self._watch_taskbar_theme, name="taskbar-theme", daemon=True).start()
        threading.Thread(target=self._watch_updates, name="update-watch", daemon=True).start()
        self.icon.run()


def main() -> int:
    folder = app_dir()
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / "tray.log", maxBytes=500_000, backupCount=1, encoding="utf-8")
    logging.basicConfig(
        level=logging.INFO, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    if already_running():
        return 0
    try:
        TrayApp().run()
    except Exception:
        _LOGGER.exception("tray app crashed")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
