import asyncio
import logging

import pytest

from conftest import make_speaker
from homepod_link.controller import CONNECTING, DISCONNECTED, RECONNECTING, STREAMING, Controller
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1")
KITCHEN = make_speaker(name="Kitchen", identifier="K1")


class FakeMute:
    def __init__(self):
        self.muted = False
        self.history = []

    def mute(self):
        if not self.muted:
            self.muted = True
            self.history.append("mute")

    def restore(self):
        if self.muted:
            self.muted = False
            self.history.append("restore")


class Home:
    """A fake house: speakers on the network, players and captures that record use."""

    def __init__(self, speakers=(LIVING,), settings=None, **controller_options):
        self.speakers = list(speakers)
        self.settings = settings or Settings()
        self.saved = []
        self.states = []
        self.players = []
        self.captures = []
        self.failures = []  # exceptions for the next play_stream calls to raise
        self.mute = FakeMute()
        home = self

        class FakePlayer:
            volume = 33

            def __init__(self, speaker):
                self.speaker = speaker
                self.volumes = []
                self.playing = asyncio.Event()
                self.end = asyncio.Event()
                self.closed = False
                home.players.append(self)

            async def __aenter__(self):
                return self

            async def __aexit__(self, *exc_info):
                self.closed = True

            async def play_stream(self, pipe):
                if home.failures:
                    raise home.failures.pop(0)
                self.playing.set()
                await self.end.wait()

            async def set_volume(self, percent):
                self.volumes.append(percent)

        class FakeCapture:
            def __init__(self, pipe):
                self.pipe = pipe
                self.events = []
                home.captures.append(self)

            def start(self):
                self.events.append("start")

            def stop(self):
                self.events.append("stop")
                self.pipe.finish()

        async def find():
            return list(home.speakers)

        options = dict(retry_delay=0.01, flow_seconds=0, poll_seconds=0.001, startup_wait=0.05, startup_retry=0.01)
        options.update(controller_options)
        self.controller = Controller(
            self.settings,
            save=lambda settings: self.saved.append((settings.speaker_id, settings.auto_connect, settings.mute_pc)),
            on_change=self.states.append,
            find=find,
            player_factory=FakePlayer,
            capture_factory=FakeCapture,
            pc_mute=self.mute,
            **options,
        )

    async def until(self, condition, timeout=2.0):
        deadline = asyncio.get_running_loop().time() + timeout
        while not condition():
            assert asyncio.get_running_loop().time() < deadline, f"timed out; state={self.controller.state}"
            await asyncio.sleep(0.002)

    async def until_phase(self, phase):
        await self.until(lambda: self.controller.state.phase == phase)

    def phases(self):
        seen = []
        for state in self.states:
            if not seen or seen[-1] != state.phase:
                seen.append(state.phase)
        return seen


@pytest.fixture
async def home():
    house = Home()
    yield house
    await house.controller.shutdown()


async def test_scan_lists_speakers_and_clears_the_scanning_flag(home):
    await home.controller.scan()

    assert home.controller.state.speakers == (LIVING,)
    assert not home.controller.state.scanning
    assert any(state.scanning for state in home.states)


async def test_scan_failure_is_reported_not_raised():
    async def broken_find():
        raise OSError("network down")

    controller = Controller(Settings(), find=broken_find)

    await controller.scan()

    assert "network down" in controller.state.error
    assert not controller.state.scanning


async def test_connect_streams_mutes_the_pc_and_remembers_the_speaker(home):
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    state = home.controller.state
    assert (state.active_id, state.active_name, state.volume) == ("L1", "Living Room", 33)
    assert home.players[0].speaker is LIVING
    assert home.captures[0].events == ["start"]
    assert home.mute.muted
    assert home.settings.speaker_id == "L1" and home.saved[-1][0] == "L1"
    assert home.phases() == [DISCONNECTED, CONNECTING, STREAMING]


async def test_pc_is_not_muted_before_the_speaker_takes_audio():
    home = Home(flow_seconds=1000)
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until(lambda: home.players and home.players[0].playing.is_set())
    await asyncio.sleep(0.02)

    assert home.controller.state.phase == CONNECTING
    assert not home.mute.muted
    await home.controller.shutdown()


async def test_disconnect_stops_capture_unmutes_and_closes(home):
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    await home.controller.disconnect()

    state = home.controller.state
    assert (state.phase, state.active_id, state.volume) == (DISCONNECTED, None, None)
    assert home.captures[0].events == ["start", "stop"]
    assert home.players[0].closed
    assert home.mute.history == ["mute", "restore"]


async def test_connect_to_unknown_speaker_does_nothing(home):
    await home.controller.scan()

    await home.controller.connect("nope")

    assert home.controller.state.phase == DISCONNECTED
    assert home.players == [] and home.saved == []


async def test_toggle_connects_then_disconnects(home):
    await home.controller.scan()

    await home.controller.toggle("L1")
    await home.until_phase(STREAMING)
    await home.controller.toggle("L1")

    assert home.controller.state.phase == DISCONNECTED


async def test_switching_speaker_ends_the_first_stream():
    home = Home(speakers=(LIVING, KITCHEN))
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    await home.controller.connect("K1")
    await home.until(lambda: home.controller.state.phase == STREAMING and home.controller.state.active_id == "K1")

    assert home.players[0].closed and not home.players[1].closed
    assert home.captures[0].events == ["start", "stop"]
    assert home.settings.speaker_id == "K1"
    await home.controller.shutdown()


async def test_failed_stream_reconnects_by_itself(home):
    home.failures.append(ConnectionError("speaker went away"))
    await home.controller.scan()

    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    assert len(home.players) == 2, "should have made a second connection"
    assert home.phases() == [DISCONNECTED, CONNECTING, RECONNECTING, STREAMING]
    assert any("speaker went away" in state.error for state in home.states)
    assert home.controller.state.error == ""
    assert home.captures[0].events == ["start", "stop"]


async def test_stream_that_ends_reconnects_and_pc_is_unmuted_meanwhile(home):
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    home.players[0].end.set()
    await home.until(lambda: len(home.players) == 2 and home.controller.state.phase == STREAMING)

    assert home.mute.history == ["mute", "restore", "mute"]


async def test_reconnect_uses_the_speakers_new_address(home):
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)
    moved = make_speaker(name="Living Room", identifier="L1", address="192.168.1.99")
    home.speakers[:] = [moved]

    home.players[0].end.set()
    await home.until(lambda: len(home.players) == 2)

    assert home.players[1].speaker is moved


async def test_disconnect_while_waiting_to_reconnect_stops_retrying():
    home = Home(retry_delay=1000)
    home.failures.append(ConnectionError("gone"))
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(RECONNECTING)

    await home.controller.disconnect()

    assert home.controller.state.phase == DISCONNECTED
    assert len(home.players) == 1


async def test_set_volume_reaches_the_player_only_while_connected(home):
    await home.controller.set_volume(50)
    assert home.controller.state.volume is None

    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)
    await home.controller.set_volume(50)

    assert home.players[0].volumes == [50]
    assert home.controller.state.volume == 50


async def test_mute_option_off_leaves_the_pc_alone():
    home = Home(settings=Settings(mute_pc=False))
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    assert home.mute.history == []
    await home.controller.shutdown()


async def test_changing_mute_option_while_streaming_applies_at_once(home):
    await home.controller.scan()
    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    await home.controller.set_mute_pc(False)
    assert not home.mute.muted and home.settings.mute_pc is False

    await home.controller.set_mute_pc(True)
    assert home.mute.muted
    assert home.saved[-1][2] is True


async def test_changing_mute_option_while_idle_only_saves_it(home):
    await home.controller.set_mute_pc(False)

    assert home.mute.history == []
    assert home.saved == [(None, False, False)]


async def test_startup_auto_connects_to_the_remembered_speaker():
    home = Home(settings=Settings(speaker_id="L1", auto_connect=True))

    await home.controller.startup()
    await home.until_phase(STREAMING)

    assert home.controller.state.active_id == "L1"
    await home.controller.shutdown()


@pytest.mark.parametrize(
    "settings",
    [Settings(speaker_id="L1", auto_connect=False), Settings(speaker_id="gone", auto_connect=True), Settings(auto_connect=True)],
)
async def test_startup_does_not_connect_without_permission_or_speaker(settings):
    home = Home(settings=settings)

    await home.controller.startup()
    await asyncio.sleep(0.02)

    assert home.controller.state.speakers == (LIVING,)
    assert home.controller.state.phase == DISCONNECTED and home.players == []


async def test_capture_failure_is_shown_and_retried(home):
    class BrokenOnce:
        calls = 0

        def __init__(self, pipe):
            self.pipe = pipe

        def start(self):
            BrokenOnce.calls += 1
            if BrokenOnce.calls == 1:
                raise RuntimeError("audio capture failed: no output device")

        def stop(self):
            self.pipe.finish()

    home.controller._capture_factory = BrokenOnce
    await home.controller.scan()

    await home.controller.connect("L1")
    await home.until_phase(STREAMING)

    assert any("no output device" in state.error for state in home.states)
    assert BrokenOnce.calls == 2


async def test_startup_waits_for_the_network_before_auto_connecting():
    home = Home(speakers=(), settings=Settings(speaker_id="L1", auto_connect=True), startup_wait=5)

    async def network_comes_up():
        await asyncio.sleep(0.05)
        home.speakers[:] = [LIVING]

    asyncio.create_task(network_comes_up())
    await home.controller.startup()
    await home.until_phase(STREAMING)

    assert home.controller.state.active_id == "L1"
    await home.controller.shutdown()


async def test_startup_stops_waiting_if_the_user_connects_first():
    home = Home(speakers=(KITCHEN,), settings=Settings(speaker_id="L1", auto_connect=True), startup_wait=5)
    await home.controller.scan()

    startup = asyncio.create_task(home.controller.startup())
    await home.controller.connect("K1")
    await asyncio.wait_for(startup, timeout=1)

    assert home.controller.state.active_id == "K1"
    await home.controller.shutdown()


async def test_dropped_audio_is_logged_while_streaming_and_summarised_at_the_end(caplog):
    caplog.set_level(logging.INFO, logger="homepod_link.controller")
    home = Home(settings=Settings(latency_mode="low"), drop_log_seconds=0.01)  # "low" holds only 60 ms
    try:
        await home.controller.scan()
        await home.controller.connect("L1")
        await home.until_phase(STREAMING)

        home.captures[0].pipe.write(bytes(44100 * 4))  # one second at once: far more than the pipe holds
        await home.until(lambda: any("audio dropped" in record.getMessage() for record in caplog.records))

        warning = next(r for r in caplog.records if "audio dropped" in r.getMessage())
        assert warning.levelno == logging.WARNING
        assert "latency mode=low" in warning.getMessage()

        await home.controller.disconnect()
    finally:
        await home.controller.shutdown()

    summary = next(r for r in caplog.records if "ended: dropped" in r.getMessage())
    assert summary.levelno == logging.INFO
    assert "Living Room" in summary.getMessage() and "latency mode=low" in summary.getMessage()


async def test_nothing_is_logged_as_dropped_when_no_audio_is_lost(caplog):
    caplog.set_level(logging.INFO, logger="homepod_link.controller")
    home = Home(drop_log_seconds=0.01)
    try:
        await home.controller.scan()
        await home.controller.connect("L1")
        await home.until_phase(STREAMING)
        await asyncio.sleep(0.05)
        await home.controller.disconnect()
    finally:
        await home.controller.shutdown()

    assert not any("audio dropped" in record.getMessage() for record in caplog.records)
    assert any("ended: dropped 0 ms in 0 events" in record.getMessage() for record in caplog.records)
