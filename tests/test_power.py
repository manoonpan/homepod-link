import asyncio
import threading

from conftest import make_speaker
from homepod_link.controller import DISCONNECTED, STREAMING, Controller
from homepod_link.power import (
    PBT_APMRESUMEAUTOMATIC,
    PBT_APMRESUMESUSPEND,
    PBT_APMSUSPEND,
    PowerWatcher,
)
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1")


def test_power_watcher_dispatches_and_debounces_resume():
    events = []
    watcher = PowerWatcher(
        on_suspend=lambda: events.append("suspend"),
        on_resume=lambda: events.append("resume"),
    )

    watcher._handle_power(PBT_APMSUSPEND)
    watcher._handle_power(PBT_APMRESUMEAUTOMATIC)
    watcher._handle_power(PBT_APMRESUMESUSPEND)  # duplicate resume within debounce window

    assert events == ["suspend", "resume"]


def test_power_watcher_starts_and_stops_thread_cleanly():
    watcher = PowerWatcher(on_suspend=lambda: None, on_resume=lambda: None)
    watcher.start()
    watcher.stop()

    assert not any(t.name == "power-watcher" and t.is_alive() for t in threading.enumerate())


class _FakeCapture:
    def __init__(self, pipe):
        self.pipe = pipe

    def start(self):
        self.pipe.write(b"\x00" * 44100 * 4)

    def stop(self):
        self.pipe.finish()


class _FakePlayer:
    def __init__(self, speaker):
        self.speaker = speaker
        self.volume = 50

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        pass

    async def play_stream(self, pipe):
        pipe.read(44)
        pipe.read(44100 * 4)
        await asyncio.sleep(10)


async def test_controller_suspend_disconnects_and_resume_reconnects():
    mutes = []

    class FakeMute:
        def mute(self):
            mutes.append("mute")

        def restore(self):
            mutes.append("restore")

    ctrl = Controller(
        Settings(),
        find=lambda: asyncio.sleep(0, result=[LIVING]),
        player_factory=_FakePlayer,
        capture_factory=_FakeCapture,
        pc_mute=FakeMute(),
        flow_seconds=0.01,
        poll_seconds=0.01,
    )
    try:
        await ctrl.scan()
        await ctrl.connect("L1")
        for _ in range(50):
            if ctrl.state.phase == STREAMING:
                break
            await asyncio.sleep(0.01)
        assert ctrl.state.phase == STREAMING

        await ctrl.suspend()
        assert ctrl.state.phase == DISCONNECTED
        assert mutes[-1] == "restore"

        await ctrl.resume(delay=0.0)
        for _ in range(50):
            if ctrl.state.phase == STREAMING:
                break
            await asyncio.sleep(0.01)
        assert ctrl.state.phase == STREAMING
    finally:
        await ctrl.shutdown()
