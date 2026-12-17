"""Find AirPlay speakers on the local network."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Sequence

HOMEPOD_MODELS = frozenset({"HomePod", "HomePodMini", "HomePodGen2"})


class SpeakerNotFound(LookupError):
    """No speaker matched the request."""


class AmbiguousSpeaker(LookupError):
    """Several speakers matched and none was named."""


@dataclass(frozen=True)
class Speaker:
    name: str
    address: str
    model: str
    identifier: str
    config: Any  # the pyatv config object needed to connect

    @property
    def is_homepod(self) -> bool:
        return self.model in HOMEPOD_MODELS


def _to_speaker(config: Any) -> Speaker:
    model = config.device_info.model
    return Speaker(
        name=config.name,
        address=str(config.address),
        model=getattr(model, "name", str(model)),
        identifier=str(config.identifier),
        config=config,
    )


async def _pyatv_scan(timeout: float) -> Sequence[Any]:
    import pyatv

    return await pyatv.scan(asyncio.get_running_loop(), timeout=int(timeout))


async def find_speakers(
    timeout: float = 5,
    homepods_only: bool = True,
    scan: Callable[[float], Awaitable[Sequence[Any]]] = _pyatv_scan,
) -> list[Speaker]:
    """Scan the network and return the speakers found, sorted by name."""
    speakers = [_to_speaker(config) for config in await scan(timeout)]
    if homepods_only:
        speakers = [speaker for speaker in speakers if speaker.is_homepod]
    return sorted(speakers, key=lambda speaker: speaker.name.lower())


def pick_speaker(speakers: Sequence[Speaker], name: str | None = None) -> Speaker:
    """Choose one speaker, by name or address when given."""
    if not speakers:
        raise SpeakerNotFound("no HomePod found on the network")

    if name is not None:
        wanted = name.strip().lower()
        for speaker in speakers:
            if wanted in (speaker.name.lower(), speaker.address):
                return speaker
        known = ", ".join(speaker.name for speaker in speakers)
        raise SpeakerNotFound(f"no speaker named {name!r} (found: {known})")

    if len(speakers) > 1:
        known = ", ".join(speaker.name for speaker in speakers)
        raise AmbiguousSpeaker(f"several speakers found, choose one with --name: {known}")

    return speakers[0]
