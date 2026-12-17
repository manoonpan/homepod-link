import io
import wave

import pytest

from conftest import FakeDevice, make_speaker
from homepod_link import cli
from homepod_link.player import HomePodPlayer


@pytest.fixture
def home(monkeypatch):
    """Patch the CLI so it sees a fake network; returns the fake device."""
    device = FakeDevice()
    state = {"speakers": [make_speaker(name="Living Room", address="192.168.1.20")], "device": device}

    async def fake_find(timeout=5, homepods_only=True):
        state["find_args"] = (timeout, homepods_only)
        return state["speakers"]

    async def fake_connect(config):
        return device

    monkeypatch.setattr(cli, "find_speakers", fake_find)
    monkeypatch.setattr(cli, "HomePodPlayer", lambda speaker: HomePodPlayer(speaker, connect=fake_connect))
    return state


def test_scan_lists_speakers(home, capsys):
    assert cli.main(["scan"]) == 0

    assert "Living Room\t192.168.1.20\tHomePodMini" in capsys.readouterr().out
    assert home["find_args"] == (5, True)


def test_scan_passes_timeout_and_all_flag(home):
    cli.main(["--timeout", "2", "--all", "scan"])

    assert home["find_args"] == (2.0, False)


def test_scan_with_no_speakers_exits_nonzero(home, capsys):
    home["speakers"] = []

    assert cli.main(["scan"]) == 1
    assert "No speakers found" in capsys.readouterr().out


def test_tone_plays_a_wav_and_leaves_volume_alone(home):
    assert cli.main(["tone", "--seconds", "0.5"]) == 0

    device = home["device"]
    (stream,) = device.streamed
    with wave.open(io.BytesIO(stream.read()), "rb") as wav:
        assert wav.getnframes() == 22050
    assert device.volumes == []
    assert device.closed


def test_volume_option_is_applied_before_playing(home, tmp_path):
    song = tmp_path / "song.mp3"
    song.write_bytes(b"x")

    assert cli.main(["play", str(song), "--volume", "30"]) == 0

    assert home["device"].volumes == [30.0]
    assert home["device"].streamed == [str(song)]


def test_play_missing_file_reports_error(home, tmp_path, capsys):
    assert cli.main(["play", str(tmp_path / "nope.mp3")]) == 1

    assert "audio file not found" in capsys.readouterr().err
    assert home["device"].closed


def test_no_speaker_reports_error_instead_of_traceback(home, capsys):
    home["speakers"] = []

    assert cli.main(["tone"]) == 1
    assert "no HomePod found" in capsys.readouterr().err


def test_several_speakers_need_a_name(home, capsys):
    home["speakers"] = [make_speaker(name="Living Room"), make_speaker(name="Kitchen")]

    assert cli.main(["tone"]) == 1
    assert "--name" in capsys.readouterr().err
    assert cli.main(["--name", "kitchen", "tone", "--seconds", "0.1"]) == 0


def test_volume_out_of_range_is_rejected_by_the_parser(home):
    with pytest.raises(SystemExit):
        cli.main(["tone", "--volume", "150"])


def test_live_streams_captured_audio_then_stops_capture(home, monkeypatch):
    events = []

    class FakeCapture:
        def __init__(self, pipe):
            self.pipe = pipe

        def start(self):
            events.append("start")
            self.pipe.write(b"\x01\x02\x03\x04")

        def stop(self):
            events.append("stop")
            self.pipe.finish()

    monkeypatch.setattr(cli, "LoopbackCapture", FakeCapture)

    assert cli.main(["live"]) == 0

    (pipe,) = home["device"].streamed
    assert events == ["start", "stop"]
    assert pipe.read(44)[:4] == b"RIFF"
    assert pipe.read(-1) == b"\x01\x02\x03\x04"


def test_live_reports_capture_failure(home, monkeypatch, capsys):
    class BrokenCapture:
        def __init__(self, pipe):
            pass

        def start(self):
            raise RuntimeError("audio capture failed: no output device")

    monkeypatch.setattr(cli, "LoopbackCapture", BrokenCapture)

    assert cli.main(["live"]) == 1
    assert "audio capture failed: no output device" in capsys.readouterr().err
    assert home["device"].streamed == []
    assert home["device"].closed
