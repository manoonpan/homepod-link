from homepod_link.pcmute import PcMute


class FakeEndpoint:
    def __init__(self, muted=False):
        self.muted = muted
        self.calls = []

    def GetMute(self):
        return int(self.muted)

    def SetMute(self, value, context):
        self.calls.append(value)
        self.muted = bool(value)


def test_mute_then_restore_unmutes():
    endpoint = FakeEndpoint()
    mute = PcMute(lambda: endpoint)

    mute.mute()
    assert endpoint.muted and mute.muted_by_us

    mute.restore()
    assert not endpoint.muted and not mute.muted_by_us


def test_output_the_user_already_muted_is_left_muted():
    endpoint = FakeEndpoint(muted=True)
    mute = PcMute(lambda: endpoint)

    mute.mute()
    mute.restore()

    assert endpoint.muted
    assert endpoint.calls == []


def test_repeated_calls_touch_the_device_once():
    endpoint = FakeEndpoint()
    mute = PcMute(lambda: endpoint)

    mute.mute()
    mute.mute()
    mute.restore()
    mute.restore()

    assert endpoint.calls == [1, 0]


def test_restore_without_mute_does_not_open_the_device():
    def no_device():
        raise AssertionError("device should not be opened")

    PcMute(no_device).restore()
