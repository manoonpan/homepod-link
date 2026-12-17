"""Connect to a speaker and send audio to it."""

from __future__ import annotations

import asyncio
import io
from pathlib import Path
from typing import Any, Awaitable, Callable

from .discovery import Speaker


async def _pyatv_connect(config: Any) -> Any:
    import pyatv

    return await pyatv.connect(config, asyncio.get_running_loop())


class HomePodPlayer:
    """Async context manager around one connection to a speaker.

    Leaving the volume unset keeps whatever volume the speaker already has.
    """

    def __init__(
        self,
        speaker: Speaker,
        connect: Callable[[Any], Awaitable[Any]] = _pyatv_connect,
    ) -> None:
        self.speaker = speaker
        self._connect = connect
        self._atv: Any = None

    async def __aenter__(self) -> "HomePodPlayer":
        self._atv = await self._connect(self.speaker.config)
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        atv, self._atv = self._atv, None
        if atv is not None:
            pending = atv.close()
            if pending:
                await asyncio.gather(*pending, return_exceptions=True)

    def _device(self) -> Any:
        if self._atv is None:
            raise RuntimeError("not connected; use 'async with HomePodPlayer(...)'")
        return self._atv

    @property
    def volume(self) -> int:
        """Current volume, 0-100 (the speaker's own level once a stream has started)."""
        return round(self._device().audio.volume)

    async def set_volume(self, percent: float) -> None:
        """Set the volume, 0-100. Applies now if playing, else to the next stream."""
        if not 0 <= percent <= 100:
            raise ValueError("volume must be between 0 and 100")
        await self._device().audio.set_volume(float(percent))

    async def play_file(self, path: str | Path) -> None:
        """Play an audio file (WAV, MP3, FLAC or OGG) and return when it ends."""
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"audio file not found: {path}")
        await self._device().stream.stream_file(str(path))

    async def play_stream(self, stream: io.BufferedIOBase) -> None:
        """Play audio read from a file-like object until it reaches EOF."""
        await self._device().stream.stream_file(stream)

    async def play_bytes(self, data: bytes) -> None:
        """Play an in-memory audio file."""
        await self.play_stream(io.BytesIO(data))
