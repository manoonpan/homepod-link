from pathlib import Path

from homepod_link.settings import Settings, app_dir, load_settings, save_settings


def test_missing_file_gives_defaults(tmp_path):
    settings = load_settings(tmp_path / "nope.json")

    assert settings == Settings(speaker_id=None, speaker_name=None, auto_connect=False, mute_pc=True)


def test_save_then_load_round_trips_and_creates_folder(tmp_path):
    path = tmp_path / "new-folder" / "settings.json"
    saved = Settings(speaker_id="AA:BB", speaker_name="ห้องนั่งเล่น", auto_connect=True, mute_pc=False)

    save_settings(saved, path)

    assert load_settings(path) == saved


def test_damaged_file_gives_defaults(tmp_path):
    path = tmp_path / "settings.json"
    for content in ("{not json", "[1, 2]", ""):
        path.write_text(content, encoding="utf-8")
        assert load_settings(path) == Settings()


def test_wrong_typed_and_unknown_values_are_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text('{"speaker_id": 5, "auto_connect": "yes", "mute_pc": false, "extra": 1}', encoding="utf-8")

    assert load_settings(path) == Settings(speaker_id=None, auto_connect=False, mute_pc=False)


def test_app_dir_is_in_the_user_folder_not_appdata():
    assert app_dir() == Path.home() / ".homepod-link"
