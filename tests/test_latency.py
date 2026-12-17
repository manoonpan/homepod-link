import asyncio

import pytest

from conftest import make_speaker
from homepod_link.controller import STREAMING, Controller
from homepod_link.latency import (
    DEFAULT_LATENCY_MODE,
    _rewrite_setup_body,
    apply_pyatv_latency,
    get_latency_profile,
)
from homepod_link.panel_model import build_panel_model
from homepod_link.settings import Settings

LIVING = make_speaker(name="Living Room", identifier="L1")


def test_get_latency_profile_falls_back_to_standard():
    assert get_latency_profile("low").key == "low"
    assert get_latency_profile("balanced").key == "balanced"
    assert get_latency_profile("standard").key == "standard"
    assert get_latency_profile("unknown").key == DEFAULT_LATENCY_MODE
    assert get_latency_profile(None).key == DEFAULT_LATENCY_MODE


def test_rewrite_setup_body_updates_latency_bounds_without_mutating_input():
    original = {
        "streams": [
            {"type": 0x60, "latencyMin": 11025, "latencyMax": 88200, "ct": 1},
        ]
    }
    low = get_latency_profile("low")

    rewritten = _rewrite_setup_body(original, low)

    assert rewritten["streams"][0]["latencyMin"] == low.latency_min_frames
    assert rewritten["streams"][0]["latencyMax"] == low.latency_max_frames
    assert original["streams"][0]["latencyMax"] == 88200
    assert _rewrite_setup_body({"other": 1}, low) == {"other": 1}


def test_apply_pyatv_latency_patches_and_restores_cleanly():
    pyatv_raop = pytest.importorskip("pyatv.protocols.raop.protocols")
    rtsp = pytest.importorskip("pyatv.support.rtsp")

    orig_reset = pyatv_raop.StreamContext.reset
    orig_setup = rtsp.RtspSession.setup

    # Standard mode is a no-op
    with apply_pyatv_latency(get_latency_profile("standard")):
        assert pyatv_raop.StreamContext.reset is orig_reset
        assert rtsp.RtspSession.setup is orig_setup

    # Low mode patches StreamContext.reset and restores on exit
    low = get_latency_profile("low")
    with apply_pyatv_latency(low):
        ctx = pyatv_raop.StreamContext()
        ctx.reset()
        assert ctx.latency == low.raop_latency_frames
        assert rtsp.RtspSession.setup is not orig_setup

    assert pyatv_raop.StreamContext.reset is orig_reset
    assert rtsp.RtspSession.setup is orig_setup


async def test_direct_pcm_source_reads_raw_frames_without_buffering():
    raop_mod = pytest.importorskip("pyatv.protocols.raop")
    from homepod_link.wavstream import PcmPipe

    orig_open = raop_mod.open_source
    pipe = PcmPipe(max_seconds=0.2, fill_silence=False)
    # 2 stereo 16-bit frames = 8 bytes (little-endian 0x0102 -> big-endian 0x0201)
    pipe.write(b"\x02\x01\x04\x03\x06\x05\x08\x07")
    pipe.finish()

    with apply_pyatv_latency(get_latency_profile("low")):
        src = await raop_mod.open_source(pipe, 44100, 2, 2)
        frames = await src.readframes(2)
        eof = await src.readframes(2)

    assert frames == b"\x01\x02\x03\x04\x05\x06\x07\x08"
    assert eof == b""
    assert raop_mod.open_source is orig_open


def test_panel_model_exposes_active_latency_option():
    model = build_panel_model(
        state=Controller(Settings()).state,
        settings=Settings(latency_mode="balanced"),
        autostart=False,
    )

    assert model.latency_mode == "balanced"
    active = [opt for opt in model.latency_options if opt.active]
    assert len(active) == 1 and active[0].key == "balanced"
    assert [opt.action for opt in model.latency_options] == [
        ("latency_mode", "low"),
        ("latency_mode", "balanced"),
        ("latency_mode", "standard"),
    ]


class _FakeCapture:
    def __init__(self, pipe):
        self.pipe = pipe
        self.started = False

    def start(self):
        self.started = True
        self.pipe.write(b"\x00" * 44100 * 4)

    def stop(self):
        self.pipe.finish()


class _FakePlayer:
    def __init__(self, speaker):
        self.speaker = speaker
        self.volume = 50
        self.closed = asyncio.Event()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        self.closed.set()

    async def play_stream(self, pipe):
        pipe.read(44)
        pipe.read(44100 * 4)
        await asyncio.sleep(10)


async def test_controller_set_latency_mode_saves_and_reconnects_when_active():
    saved = []
    players = []

    def make_player(speaker):
        p = _FakePlayer(speaker)
        players.append(p)
        return p

    class _NoMute:
        def mute(self):
            pass

        def restore(self):
            pass

    settings = Settings(latency_mode="standard")
    ctrl = Controller(
        settings,
        save=lambda s: saved.append(s.latency_mode),
        find=lambda: asyncio.sleep(0, result=[LIVING]),
        player_factory=make_player,
        capture_factory=_FakeCapture,
        pc_mute=_NoMute(),
        flow_seconds=0.01,
        poll_seconds=0.01,
    )
    await ctrl.scan()
    await ctrl.connect("L1")
    for _ in range(50):
        if ctrl.state.phase == STREAMING:
            break
        await asyncio.sleep(0.01)
    assert ctrl.state.phase == STREAMING
    assert len(players) == 1

    await ctrl.set_latency_mode("low")
    await asyncio.sleep(0.05)

    assert settings.latency_mode == "low"
    assert saved[-1] == "low"
    assert len(players) == 2, "switching latency mode while active should reconnect"

    await ctrl.shutdown()
