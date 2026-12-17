import threading
import time
from concurrent.futures import Future

import pytest

from homepod_link.volume_popup import VolumePopup, VolumeSender, popup_position

SCREEN = (1920, 1080)
SIZE = (300, 80)


def test_popup_opens_centred_above_the_pointer():
    assert popup_position((1000, 1060), SIZE, SCREEN) == (850, 968)


def test_popup_stays_on_screen_near_the_right_edge():
    x, y = popup_position((1915, 1075), SIZE, SCREEN)

    assert x + SIZE[0] <= SCREEN[0] - 12 and y + SIZE[1] <= SCREEN[1] - 12


def test_popup_opens_below_the_pointer_when_the_taskbar_is_on_top():
    assert popup_position((5, 10), SIZE, SCREEN) == (12, 22)


class ManualSend:
    """A send function whose requests finish only when the test says so."""

    def __init__(self):
        self.sent = []
        self.pending = []

    def __call__(self, value):
        self.sent.append(value)
        future = Future()
        self.pending.append(future)
        return future

    def finish_one(self):
        self.pending.pop(0).set_result(None)


def test_sender_sends_the_first_value_at_once():
    send = ManualSend()

    VolumeSender(send).request(40)

    assert send.sent == [40]


def test_sender_skips_values_that_were_overtaken_while_busy():
    send = ManualSend()
    sender = VolumeSender(send)

    for value in (40, 41, 42, 55):
        sender.request(value)
    assert send.sent == [40], "only one request may be in flight"

    send.finish_one()
    assert send.sent == [40, 55]

    send.finish_one()
    assert send.sent == [40, 55] and send.pending == []


def test_sender_is_ready_again_after_finishing():
    send = ManualSend()
    sender = VolumeSender(send)

    sender.request(40)
    send.finish_one()
    sender.request(60)

    assert send.sent == [40, 60]


def test_sender_does_not_resend_when_the_drag_returns_to_the_sent_value():
    send = ManualSend()
    sender = VolumeSender(send)

    sender.request(40)
    sender.request(45)
    sender.request(40)
    send.finish_one()

    assert send.sent == [40]


def wait_for(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def popup():
    pytest.importorskip("tkinter")
    changes = []
    window = VolumePopup(on_change=changes.append)
    window.changes = changes
    yield window
    window.stop()


def test_real_popup_shows_the_volume_and_reports_slides(popup):
    popup.show(34)
    assert wait_for(popup.visible.is_set), "popup did not open"
    assert popup.value == 34 and popup.changes == []

    popup.simulate_slide(60)
    assert wait_for(lambda: popup.changes == [60])
    assert popup.value == 60

    popup.simulate_slide(250)
    assert wait_for(lambda: popup.changes == [60, 100]), "values above 100 must be capped"


def test_real_popup_follows_the_speaker_but_not_during_a_drag(popup):
    popup.USER_HOLD_SECONDS = 0.3
    popup.show(34)
    assert wait_for(popup.visible.is_set)

    popup.update(50)
    assert wait_for(lambda: popup.value == 50)
    assert popup.changes == [], "an update from the speaker is not a user change"

    popup.simulate_slide(70)
    popup.update(52)  # stale echo arriving mid-drag
    time.sleep(0.15)
    assert popup.value == 70

    time.sleep(0.3)
    popup.update(71)
    assert wait_for(lambda: popup.value == 71)


def test_real_popup_closes_when_streaming_stops(popup):
    popup.show(34)
    assert wait_for(popup.visible.is_set)

    popup.update(None)

    assert wait_for(lambda: not popup.visible.is_set())


def test_stop_ends_the_popup_thread(popup):
    popup.show(10)
    assert wait_for(popup.visible.is_set)

    popup.stop()

    assert not any(thread.name == "volume-popup" and thread.is_alive() for thread in threading.enumerate())
