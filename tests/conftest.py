from types import SimpleNamespace

import pytest

from homepod_link.discovery import Speaker


def pytest_addoption(parser):
    parser.addoption(
        "--homepod",
        action="store_true",
        help="run tests that need a real HomePod and play a quiet sound on it",
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--homepod"):
        return
    skip = pytest.mark.skip(reason="needs a real HomePod; run with --homepod")
    for item in items:
        if "homepod" in item.keywords:
            item.add_marker(skip)


def make_config(name="Living Room", address="192.168.1.20", model="HomePodMini", identifier="AA:BB"):
    """A stand-in for a pyatv scan result."""
    return SimpleNamespace(
        name=name,
        address=address,
        identifier=identifier,
        device_info=SimpleNamespace(model=SimpleNamespace(name=model)),
    )


def make_speaker(name="Living Room", address="192.168.1.20", model="HomePodMini", identifier="AA:BB"):
    return Speaker(name=name, address=address, model=model, identifier=identifier, config=object())


class FakeDevice:
    """A stand-in for a connected pyatv device that records what it is asked."""

    def __init__(self):
        self.volumes = []
        self.streamed = []
        self.closed = False
        self.audio = SimpleNamespace(set_volume=self._set_volume, volume=33.0)
        self.stream = SimpleNamespace(stream_file=self._stream_file)

    async def _set_volume(self, level):
        self.volumes.append(level)

    async def _stream_file(self, source):
        self.streamed.append(source)

    def close(self):
        self.closed = True
        return set()


@pytest.fixture
def device():
    return FakeDevice()
