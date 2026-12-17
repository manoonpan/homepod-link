"""Generate a test tone as an in-memory WAV file."""

from __future__ import annotations

import io
import math
import struct
import wave

FADE_SECONDS = 0.01


def sine_wav(
    seconds: float = 2.0,
    freq: float = 440.0,
    amplitude: float = 0.2,
    samplerate: int = 44100,
    channels: int = 2,
) -> bytes:
    """Return a 16-bit PCM WAV file holding a sine tone.

    The tone fades in and out over 10 ms so it does not click.
    """
    if seconds <= 0:
        raise ValueError("seconds must be positive")
    if not 0 < amplitude <= 1:
        raise ValueError("amplitude must be in (0, 1]")
    if not 0 < freq < samplerate / 2:
        raise ValueError("freq must be between 0 and half the sample rate")

    total = int(seconds * samplerate)
    fade = max(1, min(int(FADE_SECONDS * samplerate), total // 2))
    peak = amplitude * 32767
    step = 2 * math.pi * freq / samplerate

    frames = bytearray()
    for index in range(total):
        envelope = min(1.0, index / fade, (total - 1 - index) / fade)
        sample = int(peak * envelope * math.sin(step * index))
        frames += struct.pack("<h", sample) * channels

    out = io.BytesIO()
    with wave.open(out, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(samplerate)
        wav.writeframes(bytes(frames))
    return out.getvalue()
