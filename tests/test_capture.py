import pytest

from homepod_link.capture import LoopbackCapture
from homepod_link.wavstream import PcmPipe


class FakeDevice:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


def test_capture_copies_device_audio_into_pipe_until_stopped():
    pipe = PcmPipe(max_seconds=60)
    opened = {}

    def open_device(samplerate, channels, on_audio):
        opened.update(format=(samplerate, channels), on_audio=on_audio, device=FakeDevice())
        return opened["device"]

    capture = LoopbackCapture(pipe, open_device=open_device)
    capture.start()
    opened["on_audio"](b"\x01\x02\x03\x04")
    opened["on_audio"](b"\x05\x06\x07\x08")
    capture.stop()

    assert opened["format"] == (44100, 2)
    assert opened["device"].closed
    pipe.read(44)
    assert pipe.read(100) == b"\x01\x02\x03\x04\x05\x06\x07\x08"
    assert pipe.read(100) == b"", "stop() must end the stream"


def test_capture_start_failure_is_reported_and_ends_stream():
    pipe = PcmPipe()

    def open_device(samplerate, channels, on_audio):
        raise OSError("no output device")

    capture = LoopbackCapture(pipe, open_device=open_device)

    with pytest.raises(RuntimeError, match="audio capture failed: no output device"):
        capture.start()

    pipe.read(44)
    assert pipe.read(100) == b""
    capture.stop()  # safe to call even though nothing was opened
