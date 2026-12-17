"""Mute this PC's speakers while the HomePod is playing.

Windows still hands the audio to loopback capture while the output is muted,
so the HomePod keeps playing.
"""

from __future__ import annotations

from typing import Any, Callable


def default_endpoint() -> Any:
    """Volume control of the default output device (has GetMute / SetMute)."""
    import sys

    # The audio capture puts its thread in COM's multithreaded mode. comtypes
    # defaults to the other mode and then fails to import on that thread, so
    # tell it to use the same one.
    if not hasattr(sys, "coinit_flags"):
        sys.coinit_flags = 0  # COINIT_MULTITHREADED
    import comtypes
    from pycaw.pycaw import AudioUtilities

    try:
        comtypes.CoInitializeEx()  # needed on every thread that touches Windows audio
    except OSError:
        pass  # this thread already has COM running in the other mode, which works too
    return AudioUtilities.GetSpeakers().EndpointVolume


class PcMute:
    """Mutes the default output and later undoes only its own muting."""

    def __init__(self, endpoint: Callable[[], Any] = default_endpoint) -> None:
        self._endpoint = endpoint
        self.muted_by_us = False

    def mute(self) -> None:
        if self.muted_by_us:
            return
        endpoint = self._endpoint()
        if endpoint.GetMute():
            return  # the user muted it; leave their choice alone
        endpoint.SetMute(1, None)
        self.muted_by_us = True

    def restore(self) -> None:
        if not self.muted_by_us:
            return
        self.muted_by_us = False
        self._endpoint().SetMute(0, None)
