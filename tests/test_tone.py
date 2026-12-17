import io
import struct
import wave

import pytest

from homepod_link.tone import sine_wav


def read_wav(data):
    with wave.open(io.BytesIO(data), "rb") as wav:
        frames = wav.readframes(wav.getnframes())
        samples = struct.unpack(f"<{len(frames) // 2}h", frames)
        return wav, samples


def test_sine_wav_has_requested_format_and_length():
    wav, samples = read_wav(sine_wav(seconds=0.5, samplerate=44100, channels=2))

    assert wav.getnchannels() == 2
    assert wav.getsampwidth() == 2
    assert wav.getframerate() == 44100
    assert wav.getnframes() == 22050
    assert len(samples) == 22050 * 2


def test_sine_wav_respects_amplitude():
    _, samples = read_wav(sine_wav(seconds=0.2, amplitude=0.1))

    peak = max(abs(sample) for sample in samples)
    assert 0.09 * 32767 < peak <= 0.1 * 32767


def test_sine_wav_has_the_requested_frequency():
    _, samples = read_wav(sine_wav(seconds=1.0, freq=440.0, channels=1))

    rising_crossings = sum(1 for a, b in zip(samples, samples[1:]) if a < 0 <= b)
    assert abs(rising_crossings - 440) <= 1


def test_sine_wav_starts_and_ends_silent_and_channels_match():
    _, samples = read_wav(sine_wav(seconds=0.2, amplitude=1.0))

    assert samples[0] == 0 and abs(samples[-1]) < 50
    assert samples[0::2] == samples[1::2]


@pytest.mark.parametrize(
    "kwargs",
    [{"seconds": 0}, {"amplitude": 0}, {"amplitude": 1.5}, {"freq": 0}, {"freq": 30000}],
)
def test_sine_wav_rejects_bad_arguments(kwargs):
    with pytest.raises(ValueError):
        sine_wav(**kwargs)
