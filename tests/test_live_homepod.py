"""Tests against a real HomePod. They play a short, quiet tone.

Run with:  pytest --homepod
"""

import pytest

from homepod_link import HomePodPlayer, find_speakers
from homepod_link.tone import sine_wav

pytestmark = pytest.mark.homepod


@pytest.fixture
async def speaker():
    speakers = await find_speakers(timeout=5)
    assert speakers, "no HomePod answered the scan"
    return speakers[0]


async def test_a_homepod_is_found_on_the_network(speaker):
    assert speaker.is_homepod
    assert speaker.address


async def test_a_quiet_tone_plays_to_the_end(speaker):
    # Low amplitude keeps it quiet without touching the speaker's volume.
    async with HomePodPlayer(speaker) as player:
        await player.play_bytes(sine_wav(seconds=1.5, amplitude=0.05))
