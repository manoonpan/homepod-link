"""Latency profiles for AirPlay streaming and safe pyatv tuning.

In 'standard' mode (default), pyatv runs completely unmodified.
In 'low' and 'balanced' modes, we:
1. Bypass pyatv's BufferedIOBaseSource (which adds ~600-800 ms via a 64 KB
   SemiSeekableBuffer, 32 KB metadata pre-read, miniaudio WAV decode/re-encode,
   and 125 ms internal buffer) by reading raw PCM directly from PcmPipe.
2. Lower pyatv's StreamContext.latency and AirPlay 2 SETUP latencyMin/latencyMax.
3. Tighten PcmPipe's max backlog and silence wait.
"""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator

from .wavstream import PcmPipe

DEFAULT_LATENCY_MODE = "standard"


@dataclass(frozen=True)
class LatencyProfile:
    key: str
    label: str
    raop_latency_frames: int
    latency_min_frames: int
    latency_max_frames: int
    pipe_max_seconds: float
    silence_wait: float
    flow_seconds: float
    direct_pcm: bool


LATENCY_PROFILES: tuple[LatencyProfile, ...] = (
    LatencyProfile(
        key="low",
        label="~150 ms",
        raop_latency_frames=6615,   # 150 ms @ 44.1 kHz
        latency_min_frames=4410,    # 100 ms
        latency_max_frames=11025,   # 250 ms
        pipe_max_seconds=0.15,      # 150 ms ceiling (above ~80 ms WASAPI burst peak)
        silence_wait=0.05,          # >= 2.5x WASAPI 20 ms period so live audio never triggers silence
        flow_seconds=0.35,
        direct_pcm=True,
    ),
    LatencyProfile(
        key="balanced",
        label="~400 ms",
        raop_latency_frames=17640,  # 400 ms @ 44.1 kHz
        latency_min_frames=8820,    # 200 ms
        latency_max_frames=26460,   # 600 ms
        pipe_max_seconds=0.25,
        silence_wait=0.05,
        flow_seconds=0.6,
        direct_pcm=True,
    ),
    LatencyProfile(
        key="standard",
        label="2s (ปกติ)",
        raop_latency_frames=66150,  # 1.5 s (pyatv default: 22050 + 44100)
        latency_min_frames=11025,   # 250 ms (pyatv default)
        latency_max_frames=88200,   # 2.0 s (pyatv default)
        pipe_max_seconds=1.0,
        silence_wait=0.05,
        flow_seconds=2.0,
        direct_pcm=False,
    ),
)

_BY_KEY = {profile.key: profile for profile in LATENCY_PROFILES}


def get_latency_profile(mode: str | None) -> LatencyProfile:
    """Return the matching LatencyProfile, falling back to 'standard'."""
    if mode in _BY_KEY:
        return _BY_KEY[mode]
    return _BY_KEY[DEFAULT_LATENCY_MODE]


def _rewrite_setup_body(body: Any, profile: LatencyProfile) -> Any:
    """Return a copy of an AirPlay 2 SETUP body with adjusted latency bounds."""
    if not isinstance(body, dict) or not isinstance(body.get("streams"), list):
        return body
    changed = False
    new_streams = []
    for stream in body["streams"]:
        if isinstance(stream, dict) and ("latencyMax" in stream or "latencyMin" in stream):
            updated = dict(stream)
            updated["latencyMin"] = profile.latency_min_frames
            updated["latencyMax"] = profile.latency_max_frames
            new_streams.append(updated)
            changed = True
        else:
            new_streams.append(stream)
    if not changed:
        return body
    updated_body = dict(body)
    updated_body["streams"] = new_streams
    return updated_body


def _read_exact(pipe: PcmPipe, count: int) -> bytes:
    """Read up to ``count`` bytes from ``pipe``, stopping early only on EOF."""
    buf = bytearray()
    while len(buf) < count:
        chunk = pipe.read(count - len(buf))
        if not chunk:
            break
        buf += chunk
    return bytes(buf)


def _make_direct_pcm_source(pipe: PcmPipe, sample_rate: int, channels: int, sample_size: int) -> Any:
    """Build a zero-buffer pyatv AudioSource that reads raw PCM from PcmPipe."""
    from pyatv.protocols.raop.audio_source import AudioSource, _to_audio_samples
    from pyatv.support.metadata import EMPTY_METADATA, MediaMetadata

    class DirectPcmAudioSource(AudioSource):
        def __init__(self) -> None:
            self._pipe = pipe
            self._sample_rate = sample_rate
            self._channels = channels
            self._sample_size = sample_size
            self._header_skipped = False

        async def readframes(self, nframes: int) -> bytes:
            loop = asyncio.get_running_loop()
            if not self._header_skipped:
                self._header_skipped = True
                await loop.run_in_executor(None, _read_exact, self._pipe, 44)
                # Drop stale audio queued while AirPlay was handshaking so live
                # playback begins with ~0 ms backlog instead of a full pipe.
                if not self._pipe.finished:
                    self._pipe.flush_buffered()
            needed = nframes * self._channels * self._sample_size
            raw = await loop.run_in_executor(None, _read_exact, self._pipe, needed)
            if not raw:
                return AudioSource.NO_FRAMES
            return _to_audio_samples(raw)

        async def close(self) -> None:
            self._pipe.finish()

        async def get_metadata(self) -> MediaMetadata:
            return EMPTY_METADATA

        @property
        def sample_rate(self) -> int:
            return self._sample_rate

        @property
        def channels(self) -> int:
            return self._channels

        @property
        def sample_size(self) -> int:
            return self._sample_size

        @property
        def duration(self) -> int:
            return 0

    return DirectPcmAudioSource()


@contextmanager
def apply_pyatv_latency(profile: LatencyProfile) -> Iterator[None]:
    """Temporarily tune pyatv's RAOP/AirPlay 2 latency for a live stream.

    When using the default 'standard' profile, this is a complete no-op so
    pyatv's built-in behaviour is untouched.
    """
    if profile.key == DEFAULT_LATENCY_MODE:
        yield
        return

    try:
        import pyatv.protocols.raop as raop_mod
        from pyatv.protocols.raop import audio_source as audio_source_mod
        from pyatv.protocols.raop.protocols import StreamContext
        from pyatv.support.rtsp import RtspSession
    except ImportError:
        yield
        return

    orig_reset = StreamContext.reset
    orig_setup = RtspSession.setup
    orig_open_raop = raop_mod.open_source
    orig_open_src = audio_source_mod.open_source

    def patched_reset(self: Any) -> None:
        orig_reset(self)
        self.latency = profile.raop_latency_frames

    async def patched_setup(self: Any, headers: Any = None, body: Any = None) -> Any:
        return await orig_setup(self, headers=headers, body=_rewrite_setup_body(body, profile))

    async def patched_open_source(
        source: Any, sample_rate: int, channels: int, sample_size: int
    ) -> Any:
        if (
            profile.direct_pcm
            and isinstance(source, PcmPipe)
            and source.samplerate == sample_rate
            and source.channels == channels
            and source.frame_bytes == channels * sample_size
        ):
            return _make_direct_pcm_source(source, sample_rate, channels, sample_size)
        return await orig_open_src(source, sample_rate, channels, sample_size)

    StreamContext.reset = patched_reset  # type: ignore[method-assign]
    RtspSession.setup = patched_setup  # type: ignore[method-assign]
    raop_mod.open_source = patched_open_source  # type: ignore[assignment]
    audio_source_mod.open_source = patched_open_source  # type: ignore[assignment]
    try:
        yield
    finally:
        StreamContext.reset = orig_reset  # type: ignore[method-assign]
        RtspSession.setup = orig_setup  # type: ignore[method-assign]
        raop_mod.open_source = orig_open_raop  # type: ignore[assignment]
        audio_source_mod.open_source = orig_open_src  # type: ignore[assignment]
