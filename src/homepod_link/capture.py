"""Capture what Windows is playing (WASAPI loopback) into a PcmPipe."""

from __future__ import annotations

from typing import Any, Callable

from .wavstream import PcmPipe

PERIOD_MS = 20


def open_default_loopback(samplerate: int, channels: int, on_audio: Callable[[bytes], Any]) -> Any:
    """Start capturing the default Windows output device.

    ``on_audio`` is called from an audio thread with 16-bit PCM bytes. Windows
    delivers nothing while the PC is silent. Returns an object with ``close()``.
    """
    import miniaudio
    from miniaudio import ffi, lib

    class LoopbackDevice(miniaudio.CaptureDevice):
        # miniaudio's Python wrapper only opens microphones; this repeats its
        # setup with the loopback device type, which the C library supports.
        def __init__(self) -> None:
            miniaudio.AbstractDevice.__init__(self)
            self.format = miniaudio.SampleFormat.SIGNED16
            self.sample_width = 2
            self.nchannels = channels
            self.sample_rate = samplerate
            self.buffersize_msec = PERIOD_MS
            self._ffi_handle = ffi.new_handle(self)
            self._devconfig = lib.ma_device_config_init(lib.ma_device_type_loopback)
            self._devconfig.sampleRate = samplerate
            self._devconfig.capture.channels = channels
            self._devconfig.capture.format = self.format.value
            self._devconfig.capture.pDeviceID = ffi.NULL
            self._devconfig.periodSizeInMilliseconds = PERIOD_MS
            self._devconfig.pUserData = self._ffi_handle
            self._devconfig.dataCallback = lib._internal_data_callback
            self._devconfig.stopCallback = lib._internal_stop_callback
            self._context = self._make_context(
                [miniaudio.Backend.WASAPI], miniaudio.ThreadPriority.HIGHEST, ""
            )
            result = lib.ma_device_init(self._context, ffi.addressof(self._devconfig), self._device)
            if result != lib.MA_SUCCESS:
                raise miniaudio.MiniaudioError("failed to open the loopback device", result)

    def sink():
        while True:
            samples = yield
            on_audio(samples.tobytes())

    generator = sink()
    next(generator)
    device = LoopbackDevice()
    device.start(generator)
    return device


class LoopbackCapture:
    """Copies system audio into a pipe between ``start`` and ``stop``."""

    def __init__(
        self,
        pipe: PcmPipe,
        open_device: Callable[[int, int, Callable[[bytes], Any]], Any] = open_default_loopback,
    ) -> None:
        self.pipe = pipe
        self._open_device = open_device
        self._device: Any = None

    def start(self) -> None:
        """Begin capturing. Raises RuntimeError if the audio device cannot be opened."""
        try:
            self._device = self._open_device(self.pipe.samplerate, self.pipe.channels, self.pipe.write)
        except Exception as error:
            self.pipe.finish()
            raise RuntimeError(f"audio capture failed: {error}") from error

    def stop(self) -> None:
        """Stop capturing and end the pipe's stream."""
        device, self._device = self._device, None
        if device is not None:
            device.close()
        self.pipe.finish()
