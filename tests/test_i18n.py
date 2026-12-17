import pytest

from conftest import make_speaker
from homepod_link.controller import STREAMING, Controller, State
from homepod_link.i18n import DEFAULT_LANGUAGE, LANGUAGES, STRINGS, normalize_language, t
from homepod_link.menu import build_menu, status_text
from homepod_link.panel_model import build_panel_model
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1")


def test_all_languages_share_the_exact_same_keys():
    base_keys = set(STRINGS[DEFAULT_LANGUAGE])
    for code, _label in LANGUAGES:
        assert set(STRINGS[code]) == base_keys


def test_normalize_language_falls_back_to_thai():
    assert normalize_language("th") == "th"
    assert normalize_language("en") == "en"
    assert normalize_language("zh") == "zh"
    assert normalize_language("fr") == DEFAULT_LANGUAGE
    assert normalize_language(None) == DEFAULT_LANGUAGE


@pytest.mark.parametrize(
    ("lang", "expected_status", "expected_quit", "expected_tile"),
    [
        ("th", "กำลังส่งเสียงไปที่ Living Room", "ออก", "ปิดเสียงคอม"),
        ("en", "Streaming to Living Room", "Quit", "Mute PC"),
        ("zh", "正在播放到 Living Room", "退出", "静音电脑"),
    ],
)
def test_menu_and_panel_model_localize_across_all_three_languages(
    lang, expected_status, expected_quit, expected_tile
):
    state = State(speakers=(LIVING,), phase=STREAMING, active_id="L1", active_name="Living Room", volume=50)
    settings = Settings(language=lang)

    assert status_text(state, lang) == expected_status

    menu = build_menu(state, settings, autostart=False)
    assert menu[0].label == expected_status
    assert menu[-1].label == expected_quit

    model = build_panel_model(state, settings, autostart=False)
    assert model.language == lang
    assert model.status_text == expected_status
    assert model.tiles[0].label == expected_tile
    assert [opt.code for opt in model.language_options] == ["th", "en", "zh"]
    assert [opt.code for opt in model.language_options if opt.active] == [lang]


async def test_controller_set_language_persists_and_normalizes():
    saved = []
    settings = Settings(language="th")
    ctrl = Controller(settings, save=lambda s: saved.append(s.language))

    await ctrl.set_language("en")
    assert settings.language == "en" and saved == ["en"]

    await ctrl.set_language("zh")
    assert settings.language == "zh" and saved == ["en", "zh"]

    await ctrl.set_language("invalid")
    assert settings.language == "th" and saved == ["en", "zh", "th"]
