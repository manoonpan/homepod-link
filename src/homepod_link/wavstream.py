"""An endless WAV stream that a capture thread writes and the sender reads."""

from __future__ import annotations

import io
import struct
import threading
import time

UNKNOWN_SIZE = 0xFFFFFFFF
# The decoder pyatv uses reads nothing when the data size is 0xFFFFFFFF on a
# stream it cannot seek, so claim the largest whole-frame size instead. At
# 44.1 kHz 16-bit stereo that is about 6.7 hours, after which the stream ends.
MAX_DATA_SIZE = 0xFFFFFFFC


def streaming_wav_header(samplerate: int = 44100, channels: int = 2, sample_bytes: int = 2) -> bytes:
    """Return a 44-byte PCM WAV header for a live stream with no known end."""
    frame_bytes = channels * sample_bytes
    return (
        b"RIFF"
        + struct.pack("<I", UNKNOWN_SIZE)
        + b"WAVEfmt "
        + struct.pack(
            "<IHHIIHH",
            16,  # fmt chunk size
            1,  # PCM
            channels,
            samplerate,
            samplerate * frame_bytes,
            frame_bytes,
            sample_bytes * 8,
        )
        + b"data"
        + struct.pack("<I", MAX_DATA_SIZE)
    )


class PcmPipe(io.BufferedIOBase):
    """Thread-safe pipe that looks like a WAV file being written live.

    A reader gets the WAV header first, then whatever PCM has been written.
    ``read`` blocks until data arrives or ``finish`` is called. When the reader
    falls behind by more than ``max_seconds``, the oldest audio is dropped so
    the stream stays close to real time.

    Windows captures nothing while the PC is silent. With ``fill_silence``, a
    read that finds no audio for ``SILENCE_WAIT`` seconds returns silence
    instead of blocking, at real-time pace, so the speaker connection stays fed.
    """

    SILENCE_WAIT = 0.05

    def __init__(
        self,
        samplerate: int = 44100,
        channels: int = 2,
        sample_bytes: int = 2,
        max_seconds: float = 1.0,
        fill_silence: bool = False,
        silence_wait: float | None = None,
    ) -> None:
        super().__init__()
        self.samplerate = samplerate
        self.channels = channels
        self.frame_bytes = channels * sample_bytes
        self.dropped_bytes = 0
        self.dropped_events = 0  # how many writes had to throw old audio away
        self.peak_bytes = 0  # most audio ever waiting for the reader at once
        self.bytes_read = 0  # header included; shows whether a reader is consuming
        self._byte_rate = samplerate * self.frame_bytes
        self._fill_silence = fill_silence
        self._silence_wait = self.SILENCE_WAIT if silence_wait is None else silence_wait
        self._last_supply = time.monotonic()
        self._max_bytes = int(max_seconds * samplerate) * self.frame_bytes
        self._header = bytearray(streaming_wav_header(samplerate, channels, sample_bytes))
        self._pcm = bytearray()
        self._finished = False
        self._cond = threading.Condition()

    def readable(self) -> bool:
        return True

    @property
    def max_ms(self) -> float:
        """How much audio the pipe may hold before it starts dropping, in milliseconds."""
        return self.bytes_to_ms(self._max_bytes)

    @property
    def finished(self) -> bool:
        return self._finished

    def bytes_to_ms(self, count: int) -> float:
        return count * 1000.0 / self._byte_rate

    def flush_buffered(self) -> None:
        """Discard stale PCM queued before playback started and reset drop counters."""
        with self._cond:
            self._pcm.clear()
            self.dropped_bytes = 0
            self.dropped_events = 0
            self.peak_bytes = 0
            self._last_supply = time.monotonic()

    def seekable(self) -> bool:
        return False

    def write(self, data) -> int:
        with self._cond:
            if self._finished:
                return 0
            self._pcm += data
            self._last_supply = time.monotonic()
            self.peak_bytes = max(self.peak_bytes, len(self._pcm))
            overflow = len(self._pcm) - self._max_bytes
            if overflow > 0:
                # Drop whole frames only, so the channels never swap.
                drop = -(-overflow // self.frame_bytes) * self.frame_bytes
                del self._pcm[:drop]
                self.dropped_bytes += drop
                self.dropped_events += 1
            self._cond.notify_all()
        return len(data)

    def read(self, size: int = -1) -> bytes:
        if size == 0:
            return b""
        with self._cond:
            while not self._header and not self._pcm and not self._finished:
                if not self._fill_silence:
                    self._cond.wait()
                    continue
                # Wait only until SILENCE_WAIT of audio is missing; after that,
                # hand out the missing time as silence without further delay.
                wait = self._silence_wait - (time.monotonic() - self._last_supply)
                if wait <= 0 or not self._cond.wait(wait):
                    return self._silence(size)
            source = self._header if self._header else self._pcm
            count = len(source) if size is None or size < 0 else min(size, len(source))
            data = bytes(source[:count])
            del source[:count]
            self.bytes_read += count
            return data

    def _silence(self, size: int) -> bytes:
        """Zeros for the time since audio was last supplied, in whole frames."""
        owed = int((time.monotonic() - self._last_supply) * self._byte_rate)
        if size is not None and size >= 0:
            owed = min(owed, size)
        owed -= owed % self.frame_bytes
        self._last_supply += owed / self._byte_rate
        owed = owed or self.frame_bytes
        self.bytes_read += owed
        return bytes(owed)

    def finish(self) -> None:
        """Mark the end of the stream; readers drain what is left, then get EOF."""
        with self._cond:
            self._finished = True
            self._cond.notify_all()
