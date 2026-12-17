import pytest

from conftest import make_config, make_speaker
from homepod_link.discovery import AmbiguousSpeaker, SpeakerNotFound, find_speakers, pick_speaker


def fake_scan(*configs):
    async def scan(timeout):
        scan.timeout = timeout
        return list(configs)

    return scan


async def test_find_speakers_maps_scan_results():
    scan = fake_scan(make_config(name="Living Room", address="192.168.1.20", model="HomePodMini"))

    speakers = await find_speakers(timeout=3, scan=scan)

    assert scan.timeout == 3
    assert len(speakers) == 1
    speaker = speakers[0]
    assert (speaker.name, speaker.address, speaker.model) == ("Living Room", "192.168.1.20", "HomePodMini")
    assert speaker.is_homepod


async def test_find_speakers_keeps_only_homepods_by_default():
    scan = fake_scan(
        make_config(name="TV", model="AppleTV4KGen3"),
        make_config(name="Kitchen", model="HomePodGen2"),
        make_config(name="Bedroom", model="HomePod"),
    )

    assert [s.name for s in await find_speakers(scan=scan)] == ["Bedroom", "Kitchen"]
    assert [s.name for s in await find_speakers(scan=scan, homepods_only=False)] == ["Bedroom", "Kitchen", "TV"]


async def test_find_speakers_returns_empty_list_when_nothing_found():
    assert await find_speakers(scan=fake_scan()) == []


def test_pick_speaker_returns_the_only_one():
    speaker = make_speaker()
    assert pick_speaker([speaker]) is speaker


def test_pick_speaker_matches_name_ignoring_case_and_address():
    living = make_speaker(name="Living Room", address="192.168.1.20")
    kitchen = make_speaker(name="Kitchen", address="192.168.1.21")

    assert pick_speaker([living, kitchen], "kitchen") is kitchen
    assert pick_speaker([living, kitchen], " LIVING ROOM ") is living
    assert pick_speaker([living, kitchen], "192.168.1.21") is kitchen


def test_pick_speaker_fails_when_none_found():
    with pytest.raises(SpeakerNotFound):
        pick_speaker([])


def test_pick_speaker_fails_on_unknown_name_and_lists_known_ones():
    with pytest.raises(SpeakerNotFound, match="Living Room"):
        pick_speaker([make_speaker(name="Living Room")], "Garage")


def test_pick_speaker_refuses_to_guess_between_several():
    speakers = [make_speaker(name="Living Room"), make_speaker(name="Kitchen")]
    with pytest.raises(AmbiguousSpeaker, match="Kitchen"):
        pick_speaker(speakers)
