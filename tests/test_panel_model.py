from conftest import make_speaker
from homepod_link.controller import CONNECTING, DISCONNECTED, RECONNECTING, STREAMING, State
from homepod_link.panel_model import MuteMemory, build_panel_model, format_model
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1", model="HomePodMini")
BEDROOM = make_speaker(name="Bedroom", identifier="B1", model="HomePod")


def test_format_model_prettifies_homepod_names():
    assert format_model("HomePodMini") == "HomePod mini"
    assert format_model("HomePodGen2") == "HomePod (Gen 2)"
    assert format_model("HomePod") == "HomePod"
    assert format_model("AppleTV4K") == "AppleTV4K"


def test_speaker_cards_reflect_active_streaming_and_idle_states():
    state = State(
        speakers=(LIVING, BEDROOM),
        phase=STREAMING,
        active_id="L1",
        active_name="Living Room",
        volume=65,
    )

    model = build_panel_model(state, Settings(), autostart=False)

    assert len(model.cards) == 2
    living, bedroom = model.cards
    assert living.active and living.streaming and not living.busy
    assert living.volume == 65 and not living.muted
    assert living.address == LIVING.address
    assert living.subtitle == "กำลังส่งเสียง"
    assert living.action == ("toggle", "L1")

    assert not bedroom.active and not bedroom.streaming and bedroom.volume is None
    assert bedroom.subtitle == "พร้อมเชื่อมต่อ"
    assert bedroom.action == ("toggle", "B1")
    assert not model.can_play_tone


def test_muted_streaming_card_marks_muted_subtitle():
    state = State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", volume=0)

    card = build_panel_model(state, Settings(), autostart=False).cards[0]

    assert card.muted is True
    assert card.subtitle == "ปิดเสียงชั่วคราว"


def test_connecting_and_reconnecting_cards_show_busy_state():
    connecting = build_panel_model(
        State(speakers=(LIVING,), phase=CONNECTING, active_id="L1", active_name="Living Room"),
        Settings(),
        autostart=False,
    )
    reconnecting = build_panel_model(
        State(speakers=(LIVING,), phase=RECONNECTING, active_id="L1", active_name="Living Room", error="lost"),
        Settings(),
        autostart=False,
    )

    assert connecting.cards[0].busy and not connecting.cards[0].streaming
    assert "เชื่อมต่อ" in connecting.cards[0].subtitle
    assert reconnecting.cards[0].busy and reconnecting.error == "lost"


def test_tiles_mirror_settings_and_offer_opposite_actions():
    model = build_panel_model(
        State(speakers=(LIVING,)),
        Settings(mute_pc=True, auto_connect=False, show_all_airplay=True),
        autostart=True,
    )

    assert [(t.key, t.checked, t.action) for t in model.tiles] == [
        ("mute_pc", True, ("mute_pc", False)),
        ("auto_connect", False, ("auto_connect", True)),
        ("autostart", True, ("autostart", False)),
    ]
    assert model.show_all_airplay is True
    assert model.can_play_tone is True


def test_status_phase_becomes_scanning_only_when_disconnected():
    scanning = build_panel_model(State(scanning=True), Settings(), autostart=False)
    streaming_and_scanning = build_panel_model(
        State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", scanning=True),
        Settings(),
        autostart=False,
    )

    assert scanning.status_phase == "scanning"
    assert streaming_and_scanning.status_phase == STREAMING


def test_mute_memory_mutes_to_zero_and_restores_previous_volume():
    mem = MuteMemory()

    assert mem.toggle_target(72) == 0
    assert mem.toggle_target(0) == 72

    mem.note(35)
    assert mem.toggle_target(0) == 35
    assert mem.toggle_target(None) == 35


def test_theme_options_reflect_active_theme_and_fallback():
    glass = build_panel_model(State(), Settings(theme="glass"), autostart=False)
    dark = build_panel_model(State(), Settings(theme="dark"), autostart=False)
    fallback = build_panel_model(State(), Settings(theme="unknown"), autostart=False)

    assert glass.theme == "glass"
    assert [opt.key for opt in glass.theme_options if opt.active] == ["glass"]
    assert dark.theme == "dark"
    assert [opt.key for opt in dark.theme_options if opt.active] == ["dark"]
    assert fallback.theme == "glass"
