import io

import pytest

from conftest import make_speaker
from homepod_link.player import HomePodPlayer


def connect_to(device):
    async def connect(config):
        connect.config = config
        return device

    return connect


async def test_connects_with_speaker_config_and_closes_on_exit(device):
    speaker = make_speaker()
    connect = connect_to(device)

    async with HomePodPlayer(speaker, connect=connect):
        assert connect.config is speaker.config
        assert not device.closed

    assert device.closed


async def test_closes_even_when_playback_fails(device):
    with pytest.raises(RuntimeError, match="boom"):
        async with HomePodPlayer(make_speaker(), connect=connect_to(device)):
            raise RuntimeError("boom")

    assert device.closed


async def test_play_file_streams_the_path(device, tmp_path):
    song = tmp_path / "song.wav"
    song.write_bytes(b"RIFF")

    async with HomePodPlayer(make_speaker(), connect=connect_to(device)) as player:
        await player.play_file(song)

    assert device.streamed == [str(song)]


async def test_play_file_rejects_missing_file_without_streaming(device, tmp_path):
    async with HomePodPlayer(make_speaker(), connect=connect_to(device)) as player:
        with pytest.raises(FileNotFoundError):
            await player.play_file(tmp_path / "missing.mp3")

    assert device.streamed == []


async def test_play_bytes_streams_a_file_like_object(device):
    async with HomePodPlayer(make_speaker(), connect=connect_to(device)) as player:
        await player.play_bytes(b"audio-data")

    (stream,) = device.streamed
    assert isinstance(stream, io.BufferedIOBase)
    assert stream.read() == b"audio-data"


async def test_set_volume_passes_percent_through(device):
    async with HomePodPlayer(make_speaker(), connect=connect_to(device)) as player:
        await player.set_volume(25)

    assert device.volumes == [25.0]


@pytest.mark.parametrize("percent", [-1, 100.5])
async def test_set_volume_rejects_out_of_range(device, percent):
    async with HomePodPlayer(make_speaker(), connect=connect_to(device)) as player:
        with pytest.raises(ValueError):
            await player.set_volume(percent)

    assert device.volumes == []


async def test_using_player_before_connecting_is_an_error():
    player = HomePodPlayer(make_speaker())
    with pytest.raises(RuntimeError, match="not connected"):
        await player.set_volume(10)
