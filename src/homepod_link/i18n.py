"""Translations for HomePod Link (Thai, English, Simplified Chinese)."""

from __future__ import annotations

DEFAULT_LANGUAGE = "th"

LANGUAGES: tuple[tuple[str, str], ...] = (
    ("th", "ไทย"),
    ("en", "English"),
    ("zh", "中文"),
)

_LANG_KEYS = frozenset(code for code, _ in LANGUAGES)

_FONTS = {
    "th": "Leelawadee UI",
    "en": "Segoe UI",
    "zh": "Microsoft YaHei UI",
}

STRINGS: dict[str, dict[str, str]] = {
    "th": {
        "status_streaming": "กำลังส่งเสียงไปที่ {name}",
        "status_connecting": "กำลังเชื่อมต่อ {name}...",
        "status_reconnecting": "การเชื่อมต่อหลุด กำลังต่อ {name} ใหม่...",
        "status_scanning": "กำลังค้นหา HomePod...",
        "status_disconnected": "ยังไม่ได้เชื่อมต่อ",
        "no_speakers": "ไม่พบ HomePod ในเครือข่าย",
        "rescan": "ค้นหาอีกครั้ง",
        "volume": "ระดับเสียง",
        "volume_pct": "ระดับเสียง ({volume}%)",
        "volume_slider": "แถบเลื่อน...",
        "volume_popup_title": "ระดับเสียง HomePod",
        "options": "ตัวเลือก",
        "opt_mute_pc": "ปิดเสียงลำโพง PC ระหว่างเชื่อมต่อ",
        "opt_auto_connect": "เชื่อมต่ออัตโนมัติเมื่อเปิดแอป",
        "opt_autostart": "เปิดแอปพร้อม Windows",
        "open_panel": "เปิดแผงควบคุม...",
        "quit": "ออก",
        "card_streaming": "กำลังส่งเสียง",
        "card_muted": "ปิดเสียงชั่วคราว",
        "card_connecting": "กำลังเชื่อมต่อ...",
        "card_reconnecting": "การเชื่อมต่อหลุด กำลังต่อใหม่...",
        "card_ready": "พร้อมเชื่อมต่อ",
        "tile_mute_pc": "ปิดเสียงคอม",
        "tile_auto_connect": "เชื่อมอัตโนมัติ",
        "tile_autostart": "เปิดพร้อมเครื่อง",
        "latency_label": "ความหน่วง",
        "latency_low": "~150 ms",
        "latency_balanced": "~400 ms",
        "latency_standard": "2s (ปกติ)",
        "mute": "Mute",
        "muted": "Muted",
        "settings_title": "การตั้งค่าเพิ่มเติม",
        "show_all_title": "แสดงอุปกรณ์ AirPlay ทั้งหมด",
        "show_all_desc": "รวม Apple TV, Mac และลำโพงอื่น",
        "on": "เปิด",
        "off": "ปิด",
        "language_label": "ภาษา",
        "theme_label": "ธีม",
        "theme_glass": "Liquid Glass",
        "theme_dark": "Win11 Dark",
        "test_tone": "ทดสอบเสียง (Tone)",
        "open_logs": "เปิดโฟลเดอร์ Log",
        "credit": "HomePod Link v{version} · พัฒนาโดย {author}",
    },
    "en": {
        "status_streaming": "Streaming to {name}",
        "status_connecting": "Connecting to {name}...",
        "status_reconnecting": "Connection lost, reconnecting to {name}...",
        "status_scanning": "Scanning for HomePod...",
        "status_disconnected": "Not connected",
        "no_speakers": "No HomePod found on network",
        "rescan": "Scan again",
        "volume": "Volume",
        "volume_pct": "Volume ({volume}%)",
        "volume_slider": "Slider...",
        "volume_popup_title": "HomePod Volume",
        "options": "Options",
        "opt_mute_pc": "Mute PC speakers while connected",
        "opt_auto_connect": "Auto-connect on launch",
        "opt_autostart": "Start with Windows",
        "open_panel": "Open control panel...",
        "quit": "Quit",
        "card_streaming": "Streaming",
        "card_muted": "Muted",
        "card_connecting": "Connecting...",
        "card_reconnecting": "Reconnecting...",
        "card_ready": "Ready to connect",
        "tile_mute_pc": "Mute PC",
        "tile_auto_connect": "Auto-Connect",
        "tile_autostart": "Run at Login",
        "latency_label": "Latency",
        "latency_low": "~150 ms",
        "latency_balanced": "~400 ms",
        "latency_standard": "2s (Default)",
        "mute": "Mute",
        "muted": "Muted",
        "settings_title": "More settings",
        "show_all_title": "Show all AirPlay devices",
        "show_all_desc": "Includes Apple TV, Mac & other speakers",
        "on": "On",
        "off": "Off",
        "language_label": "Language",
        "theme_label": "Theme",
        "theme_glass": "Liquid Glass",
        "theme_dark": "Win11 Dark",
        "test_tone": "Test tone",
        "open_logs": "Open log folder",
        "credit": "HomePod Link v{version} · by {author}",
    },
    "zh": {
        "status_streaming": "正在播放到 {name}",
        "status_connecting": "正在连接 {name}...",
        "status_reconnecting": "连接断开，正在重连 {name}...",
        "status_scanning": "正在搜索 HomePod...",
        "status_disconnected": "未连接",
        "no_speakers": "未在网络中找到 HomePod",
        "rescan": "重新搜索",
        "volume": "音量",
        "volume_pct": "音量 ({volume}%)",
        "volume_slider": "音量滑块...",
        "volume_popup_title": "HomePod 音量",
        "options": "选项",
        "opt_mute_pc": "连接时静音电脑扬声器",
        "opt_auto_connect": "启动时自动连接",
        "opt_autostart": "开机自动启动",
        "open_panel": "打开控制面板...",
        "quit": "退出",
        "card_streaming": "正在播放",
        "card_muted": "已静音",
        "card_connecting": "正在连接...",
        "card_reconnecting": "正在重连...",
        "card_ready": "可连接",
        "tile_mute_pc": "静音电脑",
        "tile_auto_connect": "自动连接",
        "tile_autostart": "开机自启",
        "latency_label": "延迟",
        "latency_low": "~150 ms",
        "latency_balanced": "~400 ms",
        "latency_standard": "2s (默认)",
        "mute": "静音",
        "muted": "已静音",
        "settings_title": "更多设置",
        "show_all_title": "显示所有 AirPlay 设备",
        "show_all_desc": "包含 Apple TV、Mac 及其他扬声器",
        "on": "开",
        "off": "关",
        "language_label": "语言",
        "theme_label": "主题",
        "theme_glass": "Liquid Glass",
        "theme_dark": "Win11 Dark",
        "test_tone": "测试音 (Tone)",
        "open_logs": "打开日志文件夹",
        "credit": "HomePod Link v{version} · 开发者 {author}",
    },
}


def normalize_language(lang: str | None) -> str:
    if lang in _LANG_KEYS:
        return lang
    return DEFAULT_LANGUAGE


def ui_font(lang: str | None) -> str:
    return _FONTS[normalize_language(lang)]


def t(key: str, lang: str | None = DEFAULT_LANGUAGE, **kwargs: object) -> str:
    table = STRINGS[normalize_language(lang)]
    template = table[key]
    return template.format(**kwargs) if kwargs else template
