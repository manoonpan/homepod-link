"""Keeps one live stream to a chosen speaker going and reports its state.

Everything here runs on one asyncio loop. The tray talks to it through Engine.
"""

from __future__ import annotations

import asyncio
import logging
import threading
from concurrent.futures import Future
from contextlib import suppress
from dataclasses import dataclass, replace
from typing import Any, Awaitable, Callable, Coroutine, Sequence

from .capture import LoopbackCapture
from .discovery import Speaker, find_speakers
from .i18n import normalize_language
from .latency import apply_pyatv_latency, get_latency_profile
from .pcmute import PcMute
from .player import HomePodPlayer
from .settings import Settings
from .wavstream import PcmPipe

_LOGGER = logging.getLogger(__name__)

DISCONNECTED = "disconnected"
CONNECTING = "connecting"
STREAMING = "streaming"
RECONNECTING = "reconnecting"


@dataclass(frozen=True)
class State:
    speakers: tuple[Speaker, ...] = ()
    scanning: bool = False
    phase: str = DISCONNECTED
    active_id: str | None = None
    active_name: str | None = None
    volume: int | None = None
    error: str = ""


class Controller:
    def __init__(
        self,
        settings: Settings,
        save: Callable[[Settings], None] = lambda settings: None,
        on_change: Callable[[State], None] = lambda state: None,
        find: Callable[[], Awaitable[Sequence[Speaker]]] = find_speakers,
        player_factory: Callable[[Speaker], Any] = HomePodPlayer,
        capture_factory: Callable[[PcmPipe], Any] = LoopbackCapture,
        pc_mute: Any = None,
        retry_delay: float = 3.0,
        flow_seconds: float = 2.0,
        poll_seconds: float = 0.25,
        startup_wait: float = 120.0,
        startup_retry: float = 5.0,
        drop_log_seconds: float = 1.0,
    ) -> None:
        self.settings = settings
        self.state = State()
        self._save = save
        self._on_change = on_change
        self._find = find
        self._player_factory = player_factory
        self._capture_factory = capture_factory
        self._pc_mute = pc_mute if pc_mute is not None else PcMute()
        self._retry_delay = retry_delay
        self._flow_seconds = flow_seconds
        self._poll_seconds = poll_seconds
        self._startup_wait = startup_wait
        self._startup_retry = startup_retry
        self._drop_log_seconds = drop_log_seconds
        self._task: asyncio.Task | None = None
        self._player: Any = None
        self._suspended_speaker_id: str | None = None

    # --- state -----------------------------------------------------------

    def _set(self, **changes: Any) -> None:
        new_state = replace(self.state, **changes)
        if new_state != self.state:
            self.state = new_state
            try:
                self._on_change(new_state)
            except Exception:
                _LOGGER.exception("state listener failed")

    def _save_settings(self) -> None:
        try:
            self._save(self.settings)
        except Exception:
            _LOGGER.exception("could not save settings")

    # --- commands --------------------------------------------------------

    async def startup(self) -> None:
        """Scan, then reconnect to the remembered speaker if the user asked for that.

        Right after Windows starts, Wi-Fi may not be up yet, so keep scanning for
        the remembered speaker for up to ``startup_wait`` seconds.
        """
        await self.scan()
        wanted = self.settings.speaker_id if self.settings.auto_connect else None
        if not wanted:
            return
        deadline = asyncio.get_running_loop().time() + self._startup_wait
        while self._speaker(wanted) is None and asyncio.get_running_loop().time() < deadline:
            await asyncio.sleep(self._startup_retry)
            if self._task is not None:
                return  # the user picked a speaker in the meantime
            await self.scan()
        if self._task is None:
            await self.connect(wanted)

    async def scan(self) -> None:
        self._set(scanning=True)
        try:
            self._set(speakers=tuple(await self._find()), scanning=False)
        except Exception as error:
            _LOGGER.exception("scan failed")
            self._set(scanning=False, error=f"scan failed: {error}")

    async def connect(self, identifier: str) -> None:
        speaker = self._speaker(identifier)
        if speaker is None:
            return
        await self.disconnect()
        self.settings.speaker_id = speaker.identifier
        self.settings.speaker_name = speaker.name
        self._save_settings()
        self._task = asyncio.create_task(self._run_session(speaker))

    async def disconnect(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    async def toggle(self, identifier: str) -> None:
        if self.state.active_id == identifier:
            await self.disconnect()
        else:
            await self.connect(identifier)

    async def set_volume(self, percent: int) -> None:
        if self._player is None:
            return
        await self._player.set_volume(percent)
        self._set(volume=int(percent))

    async def set_mute_pc(self, enabled: bool) -> None:
        self.settings.mute_pc = enabled
        self._save_settings()
        if self.state.phase == STREAMING:
            self._apply_mute()

    async def set_auto_connect(self, enabled: bool) -> None:
        self.settings.auto_connect = enabled
        self._save_settings()

    async def set_show_all_airplay(self, enabled: bool) -> None:
        self.settings.show_all_airplay = enabled
        self._save_settings()
        await self.scan()

    async def set_latency_mode(self, mode: str) -> None:
        profile = get_latency_profile(mode)
        if self.settings.latency_mode == profile.key:
            return
        self.settings.latency_mode = profile.key
        self._save_settings()
        if self.state.active_id is not None:
            await self.connect(self.state.active_id)

    async def set_language(self, lang: str) -> None:
        normalized = normalize_language(lang)
        if self.settings.language == normalized:
            return
        self.settings.language = normalized
        self._save_settings()

    async def set_theme(self, theme: str) -> None:
        normalized = theme if theme in ("glass", "dark") else "glass"
        if self.settings.theme == normalized:
            return
        self.settings.theme = normalized
        self._save_settings()

    async def play_tone(self, identifier: str | None = None) -> None:
        """Play a short test tone on a speaker when not actively streaming."""
        if self._task is not None:
            return
        target_id = (
            identifier
            or self.settings.speaker_id
            or (self.state.speakers[0].identifier if self.state.speakers else None)
        )
        speaker = self._speaker(target_id) if target_id else None
        if speaker is None:
            return
        from .tone import sine_wav

        try:
            async with self._player_factory(speaker) as player:
                await player.play_bytes(sine_wav(seconds=1.5))
        except Exception as failure:
            _LOGGER.exception("test tone to %s failed", speaker.name)
            self._set(error=f"test tone failed: {failure}")

    async def shutdown(self) -> None:
        self._suspended_speaker_id = None
        await self.disconnect()

    async def suspend(self) -> None:
        """Pause streaming cleanly before Windows sleeps so PC speakers are unmuted."""
        if self.state.active_id is not None:
            self._suspended_speaker_id = self.state.active_id
        await self.disconnect()

    async def resume(self, delay: float = 3.0) -> None:
        """Reconnect to the speaker that was playing before Windows slept."""
        wanted = self._suspended_speaker_id
        self._suspended_speaker_id = None
        if not wanted:
            return
        if delay > 0:
            await asyncio.sleep(delay)
        if self._task is not None:
            return
        await self.scan()
        if self._task is None and self._speaker(wanted) is not None:
            await self.connect(wanted)

    # --- session ---------------------------------------------------------

    def _speaker(self, identifier: str) -> Speaker | None:
        return next((s for s in self.state.speakers if s.identifier == identifier), None)

    def _apply_mute(self) -> None:
        try:
            if self.settings.mute_pc:
                self._pc_mute.mute()
            else:
                self._pc_mute.restore()
        except Exception:
            _LOGGER.exception("could not change the PC's mute state")

    async def _run_session(self, speaker: Speaker) -> None:
        """Stream until cancelled, reconnecting whenever the stream ends or fails."""
        self._set(phase=CONNECTING, active_id=speaker.identifier, active_name=speaker.name, error="")
        try:
            while True:
                try:
                    await self._stream_once(speaker)
                    error = "stream ended"
                except Exception as failure:
                    _LOGGER.exception("stream to %s failed", speaker.name)
                    error = str(failure) or type(failure).__name__
                self._set(phase=RECONNECTING, volume=None, error=error)
                await asyncio.sleep(self._retry_delay)
                await self.scan()  # the speaker may have a new address
                speaker = self._speaker(speaker.identifier) or speaker
        finally:
            self._set(phase=DISCONNECTED, active_id=None, active_name=None, volume=None)

    async def _stream_once(self, speaker: Speaker) -> None:
        profile = get_latency_profile(self.settings.latency_mode)
        pipe = PcmPipe(
            max_seconds=profile.pipe_max_seconds,
            fill_silence=True,
            silence_wait=profile.silence_wait,
        )
        capture = self._capture_factory(pipe)
        capture.start()
        watcher = None
        drop_watcher = asyncio.create_task(self._log_drops(pipe, profile.key))
        try:
            with apply_pyatv_latency(profile):
                async with self._player_factory(speaker) as player:
                    self._player = player
                    flow_sec = min(self._flow_seconds, profile.flow_seconds)
                    watcher = asyncio.create_task(self._when_flowing(pipe, player, flow_sec))
                    await player.play_stream(pipe)
        finally:
            drop_watcher.cancel()
            if watcher is not None:
                watcher.cancel()
            self._player = None
            capture.stop()
            self._log_stream_summary(pipe, speaker, profile.key)
            try:
                self._pc_mute.restore()
            except Exception:
                _LOGGER.exception("could not unmute the PC")

    async def _log_drops(self, pipe: PcmPipe, mode: str) -> None:
        """Write a warning to the log whenever audio had to be thrown away (heard as stutter)."""
        seen_bytes = 0
        total_ms = 0.0
        while True:
            await asyncio.sleep(self._drop_log_seconds)
            dropped = pipe.dropped_bytes
            if dropped < seen_bytes:  # pipe.flush_buffered() reset the startup backlog
                seen_bytes = 0
                total_ms = 0.0
            if dropped > seen_bytes:
                lost_ms = pipe.bytes_to_ms(dropped - seen_bytes)
                total_ms += lost_ms
                seen_bytes = dropped
                _LOGGER.warning(
                    "audio dropped %.0f ms in the last %.1fs (total %.0f ms in %d events; "
                    "peak backlog %.0f ms, limit %.0f ms; latency mode=%s)",
                    lost_ms,
                    self._drop_log_seconds,
                    total_ms,
                    pipe.dropped_events,
                    pipe.bytes_to_ms(pipe.peak_bytes),
                    pipe.max_ms,
                    mode,
                )

    def _log_stream_summary(self, pipe: PcmPipe, speaker: Speaker, mode: str) -> None:
        _LOGGER.info(
            "stream to %s ended: dropped %.0f ms in %d events, peak backlog %.0f ms (limit %.0f ms), latency mode=%s",
            speaker.name,
            pipe.bytes_to_ms(pipe.dropped_bytes),
            pipe.dropped_events,
            pipe.bytes_to_ms(pipe.peak_bytes),
            pipe.max_ms,
            mode,
        )

    async def _when_flowing(self, pipe: PcmPipe, player: Any, flow_seconds: float | None = None) -> None:
        """Report 'streaming' (and mute the PC) once the speaker is really taking audio."""
        seconds = self._flow_seconds if flow_seconds is None else flow_seconds
        needed = int(seconds * pipe.samplerate) * pipe.frame_bytes
        while pipe.bytes_read < needed:
            await asyncio.sleep(self._poll_seconds)
        self._set(phase=STREAMING, volume=player.volume, error="")
        self._apply_mute()


class Engine:
    """Runs the controller's asyncio loop on a background thread."""

    def __init__(self) -> None:
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, name="homepod-engine", daemon=True)

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()

    def start(self) -> None:
        self._thread.start()

    def submit(self, coroutine: Coroutine) -> Future:
        """Run a coroutine on the loop from any thread; failures are logged."""
        future = asyncio.run_coroutine_threadsafe(coroutine, self.loop)

        def log_failure(done: Future) -> None:
            if not done.cancelled() and done.exception() is not None:
                _LOGGER.error("command failed", exc_info=done.exception())

        future.add_done_callback(log_failure)
        return future

    def stop(self) -> None:
        self.loop.call_soon_threadsafe(self.loop.stop)
        self._thread.join(timeout=5)
