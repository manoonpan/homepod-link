from homepod_link.controller import State
from homepod_link.panel_model import build_panel_model
from homepod_link.settings import Settings
from homepod_link.updater import is_newer, parse_release, parse_version


def test_parse_version_and_comparison():
    assert parse_version("v0.2.0") == (0, 2, 0)
    assert parse_version("0.10.1") == (0, 10, 1)
    assert is_newer("v0.3.0", "0.2.0") is True
    assert is_newer("v0.10.0", "0.2.0") is True
    assert is_newer("v0.2.1", "0.2.0") is True
    assert is_newer("v0.2.0", "0.2.0") is False
    assert is_newer("v0.1.9", "0.2.0") is False


def test_parse_release_picks_setup_exe_asset():
    payload = {
        "tag_name": "v0.3.0",
        "html_url": "https://github.com/manoonpan/homepod-link/releases/tag/v0.3.0",
        "draft": False,
        "prerelease": False,
        "assets": [
            {"name": "SHA256SUMS.txt", "browser_download_url": "https://example.com/SHA256SUMS.txt"},
            {
                "name": "HomePodLink-Setup-0.3.0.exe",
                "browser_download_url": "https://example.com/HomePodLink-Setup-0.3.0.exe",
            },
        ],
    }

    info = parse_release(payload, "0.2.0")

    assert info is not None
    assert info.version == "0.3.0"
    assert info.tag == "v0.3.0"
    assert info.installer_name == "HomePodLink-Setup-0.3.0.exe"
    assert info.installer_url == "https://example.com/HomePodLink-Setup-0.3.0.exe"


def test_parse_release_ignores_draft_prerelease_and_same_version():
    base = {"tag_name": "v0.3.0", "html_url": "https://example.com/r", "assets": []}

    assert parse_release({**base, "draft": True}, "0.2.0") is None
    assert parse_release({**base, "prerelease": True}, "0.2.0") is None
    assert parse_release({**base, "tag_name": "v0.2.0"}, "0.2.0") is None


def test_parse_release_allows_missing_exe_asset_for_browser_fallback():
    payload = {"tag_name": "v0.3.0", "html_url": "https://example.com/r", "assets": []}

    info = parse_release(payload, "0.2.0")

    assert info is not None
    assert info.installer_url is None
    assert info.release_url == "https://example.com/r"


def test_panel_model_carries_update_version_and_status():
    model = build_panel_model(
        State(),
        Settings(),
        autostart=False,
        update_version="0.3.0",
        update_status="downloading",
    )

    assert model.update_version == "0.3.0"
    assert model.update_status == "downloading"
