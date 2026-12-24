import struct
import threading
import time

import numpy as np
from pyatv.protocols.raop.audio_source import open_source

from homepod_link.wavstream import PcmPipe, streaming_wav_header


def test_header_describes_an_open_ended_pcm_stream():
    header = streaming_wav_header(samplerate=44100, channels=2, sample_bytes=2)

    assert len(header) == 44
    assert header[0:4] == b"RIFF" and header[8:16] == b"WAVEfmt " and header[36:40] == b"data"
    fmt_size, audio_format, channels, rate, byte_rate, block_align, bits = struct.unpack("<IHHIIHH", header[16:36])
    assert (fmt_size, audio_format, channels, rate) == (16, 1, 2, 44100)
    assert (byte_rate, block_align, bits) == (176400, 4, 16)
    data_size = struct.unpack("<I", header[40:44])[0]
    assert data_size == 0xFFFFFFFC and data_size % block_align == 0


def test_pipe_yields_header_then_pcm_in_order():
    pipe = PcmPipe()
    pipe.write(b"\x01\x02\x03\x04")
    pipe.write(b"\x05\x06\x07\x08")

    assert pipe.read(44) == streaming_wav_header()
    assert pipe.read(6) == b"\x01\x02\x03\x04\x05\x06"
    assert pipe.read(-1) == b"\x07\x08"


def test_pipe_is_readable_but_not_seekable():
    pipe = PcmPipe()
    assert pipe.readable() and not pipe.seekable()
    assert pipe.read(0) == b""


def test_read_blocks_until_data_is_written():
    pipe = PcmPipe()
    pipe.read(44)
    result = []
    reader = threading.Thread(target=lambda: result.append(pipe.read(4)))
    reader.start()
    time.sleep(0.1)
    assert reader.is_alive(), "read returned before any data was written"

    pipe.write(b"\x01\x02\x03\x04")
    reader.join(timeout=2)

    assert result == [b"\x01\x02\x03\x04"]


def test_finish_unblocks_reader_with_eof_after_draining():
    pipe = PcmPipe()
    pipe.read(44)
    pipe.write(b"\x01\x02\x03\x04")
    pipe.finish()

    assert pipe.read(100) == b"\x01\x02\x03\x04"
    assert pipe.read(100) == b""
    assert pipe.write(b"late") == 0

    blocked = PcmPipe()
    blocked.read(44)
    reader = threading.Thread(target=blocked.read, args=(4,))
    reader.start()
    blocked.finish()
    reader.join(timeout=2)
    assert not reader.is_alive()


def test_overflow_drops_oldest_whole_frames():
    pipe = PcmPipe(samplerate=10, channels=2, sample_bytes=2, max_seconds=1.0)  # holds 40 bytes
    pipe.read(44)
    frames = b"".join(bytes([n]) * 4 for n in range(12))  # 12 frames, 48 bytes

    pipe.write(frames[:38])
    pipe.write(frames[38:])

    assert pipe.dropped_bytes == 8
    assert pipe.read(-1) == frames[8:]


def test_pipe_reports_drops_peak_backlog_and_limit_in_milliseconds():
    pipe = PcmPipe(samplerate=1000, channels=2, sample_bytes=2, max_seconds=0.1)  # 4000 bytes/s, holds 400
    pipe.read(44)

    pipe.write(bytes(200))  # 50 ms waiting, nothing lost
    assert (pipe.dropped_bytes, pipe.dropped_events) == (0, 0)

    pipe.write(bytes(400))  # 150 ms would be waiting: 50 ms has to go
    pipe.write(bytes(40))  # and a little more, in a second event

    assert pipe.max_ms == 100
    assert pipe.bytes_to_ms(pipe.dropped_bytes) == 60
    assert pipe.dropped_events == 2
    assert pipe.bytes_to_ms(pipe.peak_bytes) == 150


def test_flush_buffered_discards_stale_pcm_and_resets_counters():
    pipe = PcmPipe(samplerate=1000, channels=2, sample_bytes=2, max_seconds=0.1)
    pipe.read(44)
    pipe.write(bytes(600))  # overflows and queues 400 bytes
    assert pipe.dropped_bytes > 0

    pipe.flush_buffered()
    pipe.write(b"\x01\x02\x03\x04")
    pipe.finish()

    assert (pipe.dropped_bytes, pipe.dropped_events) == (0, 0)
    assert pipe.read(-1) == b"\x01\x02\x03\x04"


def test_fill_silence_returns_zeros_at_real_time_pace_instead_of_blocking():
    pipe = PcmPipe(fill_silence=True)
    pipe.read(44)

    started = time.monotonic()
    silence = b""
    while time.monotonic() - started < 0.5:
        silence += pipe.read(4096)
    elapsed = time.monotonic() - started

    assert silence and not any(silence)
    assert len(silence) % pipe.frame_bytes == 0
    assert 0.7 * elapsed < len(silence) / 176400 < 1.1 * elapsed


def test_fill_silence_still_prefers_real_audio_and_ends_on_finish():
    pipe = PcmPipe(fill_silence=True)
    pipe.read(44)
    pipe.write(b"\x01\x02\x03\x04")

    assert pipe.read(100) == b"\x01\x02\x03\x04"
    pipe.finish()
    assert pipe.read(100) == b""


async def test_pyatv_decodes_the_pipe_as_audio():
    """The format must be accepted by the decoder pyatv uses when streaming."""
    seconds = 1.0
    t = np.arange(int(44100 * seconds)) / 44100
    mono = 0.5 * np.sin(2 * np.pi * 440 * t)
    pcm = (np.column_stack([mono, mono]) * 32767).astype("<i2").tobytes()

    pipe = PcmPipe(max_seconds=5)
    pipe.write(pcm)
    pipe.finish()

    source = await open_source(pipe, 44100, 2, 2)
    try:
        assert (source.sample_rate, source.channels, source.sample_size) == (44100, 2, 2)
        decoded = b""
        while chunk := await source.readframes(352):
            decoded += chunk
    finally:
        await source.close()

    # pyatv hands frames out big-endian, ready to send; compare as numbers.
    got = np.frombuffer(decoded, dtype=">i2")
    want = np.frombuffer(pcm, dtype="<i2")
    # pyatv drops one frame where its 64 KiB probe buffer hands over to the live
    # stream (0.37 s in, once per stream), so compare both sides of that point.
    assert 0 <= len(want) - len(got) <= 2
    assert np.array_equal(got[:30000], want[:30000])
    assert np.array_equal(got[-30000:], want[-30000:])
