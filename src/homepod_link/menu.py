"""What the tray menu shows for a given state. No GUI code here."""

from __future__ import annotations

from dataclasses import dataclass

from .controller import CONNECTING, RECONNECTING, STREAMING, State
from .i18n import DEFAULT_LANGUAGE, t
from .settings import Settings

VOLUME_STEPS = (10, 20, 30, 40, 50, 60, 70, 80, 90, 100)


@dataclass(frozen=True)
class Item:
    label: str
    action: tuple | None = None  # e.g. ("toggle", speaker_id); None = not clickable
    checked: bool | None = None  # None = no check mark
    enabled: bool = True
    default: bool = False  # runs on left-click of the tray icon
    radio: bool = False
    children: tuple["Item", ...] = ()


SEPARATOR = Item("-")


def status_text(state: State, lang: str = DEFAULT_LANGUAGE) -> str:
    name = state.active_name or ""
    if state.phase == STREAMING:
        return t("status_streaming", lang, name=name)
    if state.phase == CONNECTING:
        return t("status_connecting", lang, name=name)
    if state.phase == RECONNECTING:
        return t("status_reconnecting", lang, name=name)
    if state.scanning:
        return t("status_scanning", lang)
    return t("status_disconnected", lang)


def _preferred_id(state: State, settings: Settings) -> str | None:
    """Speaker that a left-click on the icon connects or disconnects."""
    ids = [speaker.identifier for speaker in state.speakers]
    if state.active_id:
        return state.active_id
    if settings.speaker_id in ids:
        return settings.speaker_id
    return ids[0] if len(ids) == 1 else None


def build_menu(state: State, settings: Settings, autostart: bool) -> list[Item]:
    lang = settings.language
    items = [Item(status_text(state, lang), enabled=False), SEPARATOR]

    preferred = _preferred_id(state, settings)
    for speaker in state.speakers:
        items.append(
            Item(
                speaker.name,
                action=("toggle", speaker.identifier),
                checked=speaker.identifier == state.active_id,
                default=speaker.identifier == preferred,
            )
        )
    if not state.speakers:
        items.append(Item(t("no_speakers", lang), enabled=False))
    items.append(Item(t("rescan", lang), action=("scan",), enabled=not state.scanning))
    items.append(SEPARATOR)

    streaming = state.phase == STREAMING
    volume_items = (Item(t("volume_slider", lang), action=("volume_slider",)), SEPARATOR) + tuple(
        Item(
            f"{step}%",
            action=("volume", step),
            checked=state.volume is not None and abs(state.volume - step) < 5,
            radio=True,
        )
        for step in VOLUME_STEPS
    )
    volume_label = t("volume", lang) if state.volume is None else t("volume_pct", lang, volume=state.volume)
    items.append(Item(volume_label, enabled=streaming, children=volume_items))

    items.append(
        Item(
            t("options", lang),
            children=(
                Item(t("opt_mute_pc", lang), ("mute_pc", not settings.mute_pc), checked=settings.mute_pc),
                Item(
                    t("opt_auto_connect", lang),
                    ("auto_connect", not settings.auto_connect),
                    checked=settings.auto_connect,
                ),
                Item(t("opt_autostart", lang), ("autostart", not autostart), checked=autostart),
            ),
        )
    )
    items.append(SEPARATOR)
    items.append(Item(t("quit", lang), action=("quit",)))
    return items
