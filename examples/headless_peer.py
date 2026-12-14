"""A console peer that hosts or joins a lobby and answers every message with a pong.

Handy as the second player while testing a Cave game on a single machine or over SSH.
Without --host or --join it waits for a Steam invite and joins when it is accepted.

    PYTHONPATH=src python examples/headless_peer.py --join <lobby id>
    PYTHONPATH=src python examples/headless_peer.py --host
    PYTHONPATH=src python examples/headless_peer.py
"""

from __future__ import annotations

import argparse
import time

import steamp2p

FRAME_SECONDS = 1 / 60


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--host", action="store_true", help="create a friends-only lobby")
    target.add_argument("--join", type=int, metavar="LOBBY_ID", help="join an existing lobby")
    parser.add_argument("--library", help="path to steam_api64.dll or libsteam_api.so")
    parser.add_argument("--seconds", type=float, default=300, help="how long to stay online")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    with steamp2p.Session(library_path=args.library) as session:
        if args.host:
            session.lobby.create()
        elif args.join:
            session.lobby.join(args.join)
        else:
            print("waiting for an invite", flush=True)

        deadline = time.monotonic() + args.seconds
        while time.monotonic() < deadline:
            for event in session.update():
                print(event, flush=True)
                if isinstance(event, (steamp2p.LobbyCreateFailed, steamp2p.LobbyEnterFailed)):
                    return
                if isinstance(event, steamp2p.LobbyEntered) and not session.lobby.is_owner:
                    session.messages.send(session.lobby.owner, b"hello")
            for message in session.messages.receive():
                print("received %r from %d" % (message.data, message.sender), flush=True)
                session.messages.send(message.sender, b"pong:" + message.data)
            time.sleep(FRAME_SECONDS)


if __name__ == "__main__":
    main()
