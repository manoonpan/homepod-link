"""View-model for the Quick Settings flyout panel. No GUI code here."""

from __future__ import annotations

from dataclasses import dataclass

from .controller import CONNECTING, DISCONNECTED, RECONNECTING, STREAMING, State
from .i18n import LANGUAGES, normalize_language, t
from .latency import LATENCY_PROFILES, get_latency_profile
from .menu import status_text
from .settings import Settings

_MODEL_LABELS = {
    "HomePodMini": "HomePod mini",
    "HomePodGen2": "HomePod (Gen 2)",
    "HomePod": "HomePod",
}


DEFAULT_THEME = "glass"
THEME_KEYS: tuple[str, ...] = ("glass", "dark")


def normalize_theme(theme: str | None) -> str:
    return theme if theme in THEME_KEYS else DEFAULT_THEME


def format_model(model: str) -> str:
    return _MODEL_LABELS.get(model, model or "AirPlay")


@dataclass(frozen=True)
class SpeakerCard:
    identifier: str
    name: str
    address: str
    model_badge: str
    subtitle: str
    active: bool
    streaming: bool
    busy: bool
    volume: int | None
    muted: bool
    action: tuple


@dataclass(frozen=True)
class ToggleTile:
    key: str
    label: str
    checked: bool
    action: tuple


@dataclass(frozen=True)
class LatencyOption:
    key: str
    label: str
    active: bool
    action: tuple


@dataclass(frozen=True)
class LanguageOption:
    code: str
    label: str
    active: bool
    action: tuple


@dataclass(frozen=True)
class ThemeOption:
    key: str
    label: str
    active: bool
    action: tuple


@dataclass(frozen=True)
class PanelModel:
    cards: tuple[SpeakerCard, ...]
    tiles: tuple[ToggleTile, ...]
    latency_mode: str
    latency_options: tuple[LatencyOption, ...]
    language: str
    language_options: tuple[LanguageOption, ...]
    theme: str
    theme_options: tuple[ThemeOption, ...]
    scanning: bool
    show_all_airplay: bool
    can_play_tone: bool
    status_phase: str
    status_text: str
    error: str
    update_version: str | None = None
    update_status: str = ""


class MuteMemory:
    """Remembers the last non-zero volume so Mute/Unmute restores it."""

    DEFAULT_RESTORE = 50

    def __init__(self) -> None:
        self._last_nonzero: int = self.DEFAULT_RESTORE

    def note(self, volume: int | None) -> None:
        if volume is not None and volume > 0:
            self._last_nonzero = max(1, min(100, int(volume)))

    def toggle_target(self, current_volume: int | None) -> int:
        if current_volume is None or current_volume <= 0:
            return self._last_nonzero
        self.note(current_volume)
        return 0


def build_panel_model(
    state: State,
    settings: Settings,
    autostart: bool,
    *,
    update_version: str | None = None,
    update_status: str = "",
) -> PanelModel:
    lang = normalize_language(settings.language)
    cards: list[SpeakerCard] = []
    for speaker in state.speakers:
        active = speaker.identifier == state.active_id
        streaming = active and state.phase == STREAMING
        busy = active and state.phase in (CONNECTING, RECONNECTING)
        volume = state.volume if streaming else None
        muted = streaming and volume == 0

        if streaming:
            subtitle = t("card_muted", lang) if muted else t("card_streaming", lang)
        elif active and state.phase == CONNECTING:
            subtitle = t("card_connecting", lang)
        elif active and state.phase == RECONNECTING:
            subtitle = t("card_reconnecting", lang)
        else:
            subtitle = t("card_ready", lang)

        cards.append(
            SpeakerCard(
                identifier=speaker.identifier,
                name=speaker.name,
                address=speaker.address,
                model_badge=format_model(speaker.model),
                subtitle=subtitle,
                active=active,
                streaming=streaming,
                busy=busy,
                volume=volume,
                muted=muted,
                action=("toggle", speaker.identifier),
            )
        )

    tiles = (
        ToggleTile(
            key="mute_pc",
            label=t("tile_mute_pc", lang),
            checked=settings.mute_pc,
            action=("mute_pc", not settings.mute_pc),
        ),
        ToggleTile(
            key="auto_connect",
            label=t("tile_auto_connect", lang),
            checked=settings.auto_connect,
            action=("auto_connect", not settings.auto_connect),
        ),
        ToggleTile(
            key="autostart",
            label=t("tile_autostart", lang),
            checked=autostart,
            action=("autostart", not autostart),
        ),
    )

    phase = state.phase
    if phase == DISCONNECTED and state.scanning:
        phase = "scanning"

    active_latency = get_latency_profile(settings.latency_mode).key
    latency_options = tuple(
        LatencyOption(
            key=profile.key,
            label=t(f"latency_{profile.key}", lang),
            active=profile.key == active_latency,
            action=("latency_mode", profile.key),
        )
        for profile in LATENCY_PROFILES
    )

    language_options = tuple(
        LanguageOption(
            code=code,
            label=label,
            active=code == lang,
            action=("language", code),
        )
        for code, label in LANGUAGES
    )

    active_theme = normalize_theme(settings.theme)
    theme_options = tuple(
        ThemeOption(
            key=key,
            label=t(f"theme_{key}", lang),
            active=key == active_theme,
            action=("theme", key),
        )
        for key in THEME_KEYS
    )

    return PanelModel(
        cards=tuple(cards),
        tiles=tiles,
        latency_mode=active_latency,
        latency_options=latency_options,
        language=lang,
        language_options=language_options,
        theme=active_theme,
        theme_options=theme_options,
        scanning=state.scanning,
        show_all_airplay=settings.show_all_airplay,
        can_play_tone=state.phase == DISCONNECTED and bool(state.speakers),
        status_phase=phase,
        status_text=status_text(state, lang),
        error=state.error,
        update_version=update_version,
        update_status=update_status,
    )
