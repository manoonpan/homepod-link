"""Command line: homepod scan | tone | play FILE | live."""

from __future__ import annotations

import argparse
import asyncio
import sys
from typing import Sequence

from .capture import LoopbackCapture
from .discovery import AmbiguousSpeaker, SpeakerNotFound, find_speakers, pick_speaker
from .player import HomePodPlayer
from .tone import sine_wav
from .wavstream import PcmPipe


def _volume(text: str) -> float:
    value = float(text)
    if not 0 <= value <= 100:
        raise argparse.ArgumentTypeError("volume must be between 0 and 100")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="homepod", description=__doc__)
    parser.add_argument("--name", help="speaker name or IP address (needed when several are found)")
    parser.add_argument("--timeout", type=float, default=5, help="scan time in seconds (default 5)")
    parser.add_argument("--all", action="store_true", help="include AirPlay devices that are not HomePods")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("scan", help="list speakers on the network")

    tone = commands.add_parser("tone", help="play a test tone")
    tone.add_argument("--seconds", type=float, default=2.0)
    tone.add_argument("--freq", type=float, default=440.0)
    tone.add_argument("--amplitude", type=float, default=0.2, help="0-1, loudness of the tone itself")
    tone.add_argument("--volume", type=_volume, help="speaker volume 0-100 (default: leave as is)")

    play = commands.add_parser("play", help="play an audio file")
    play.add_argument("file")
    play.add_argument("--volume", type=_volume, help="speaker volume 0-100 (default: leave as is)")

    live = commands.add_parser("live", help="send what this PC is playing, until Ctrl+C")
    live.add_argument("--seconds", type=float, help="stop after this many seconds")
    live.add_argument("--volume", type=_volume, help="speaker volume 0-100 (default: leave as is)")

    return parser


async def _live(player: HomePodPlayer, seconds: float | None) -> None:
    pipe = PcmPipe(fill_silence=True)
    capture = LoopbackCapture(pipe)
    capture.start()
    timer = None
    if seconds is not None:
        timer = asyncio.get_running_loop().call_later(seconds, pipe.finish)
    try:
        await player.play_stream(pipe)
    finally:
        if timer is not None:
            timer.cancel()
        capture.stop()


async def run(args: argparse.Namespace) -> int:
    speakers = await find_speakers(timeout=args.timeout, homepods_only=not args.all)

    if args.command == "scan":
        if not speakers:
            print("No speakers found.")
            return 1
        for speaker in speakers:
            print(f"{speaker.name}\t{speaker.address}\t{speaker.model}")
        return 0

    speaker = pick_speaker(speakers, args.name)
    print(f"Connecting to {speaker.name} ({speaker.address})...")
    async with HomePodPlayer(speaker) as player:
        if args.volume is not None:
            await player.set_volume(args.volume)
        if args.command == "tone":
            await player.play_bytes(sine_wav(args.seconds, args.freq, args.amplitude))
        elif args.command == "play":
            await player.play_file(args.file)
        elif args.command == "live":
            print("Streaming system audio. Press Ctrl+C to stop.")
            await _live(player, args.seconds)
    print("Done.")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return asyncio.run(run(args))
    except KeyboardInterrupt:
        print("Stopped.")
        return 0
    except (SpeakerNotFound, AmbiguousSpeaker, FileNotFoundError, ValueError, RuntimeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
