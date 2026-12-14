"""A console player that walks in circles, for testing player replication without a second game.

It speaks the packet format of examples/cave/SteamPlayers.py: once it hears another
player's position, it walks around that spot and reports how many states it received.

    PYTHONPATH=src python examples/walker_bot.py --join <lobby id>
    PYTHONPATH=src python examples/walker_bot.py
"""

from __future__ import annotations

import argparse
import math
import struct
import time

import steamp2p

STATE_FORMAT = "<B3f4fB"
STATE_KIND = 1
STATE_CHANNEL = 1
WALK_ANIMATION = 1
SEND_INTERVAL = 1 / 20
RADIUS = 3.0
ANGULAR_SPEED = 0.6


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--join", type=int, metavar="LOBBY_ID", help="join a lobby instead of waiting for an invite")
    parser.add_argument("--library", help="path to steam_api64.dll or libsteam_api.so")
    parser.add_argument("--seconds", type=float, default=300, help="how long to stay online")
    return parser.parse_args()


def walking_state(center: tuple, angle: float) -> bytes:
    x = center[0] + RADIUS * math.cos(angle)
    z = center[2] + RADIUS * math.sin(angle)
    heading = -angle
    return struct.pack(
        STATE_FORMAT,
        STATE_KIND,
        x, center[1], z,
        0.0, math.sin(heading / 2), 0.0, math.cos(heading / 2),
        WALK_ANIMATION,
    )


def main() -> None:
    args = parse_args()
    with steamp2p.Session(library_path=args.library) as session:
        if args.join:
            session.lobby.join(args.join)
        else:
            print("waiting for an invite", flush=True)

        center = None
        received = 0
        started = time.monotonic()
        last_send = last_report = started
        while time.monotonic() - started < args.seconds:
            now = time.monotonic()
            for event in session.update():
                print(event, flush=True)

            for message in session.messages.receive(channel=STATE_CHANNEL):
                if len(message.data) != struct.calcsize(STATE_FORMAT):
                    continue
                state = struct.unpack(STATE_FORMAT, message.data)
                received += 1
                if center is None:
                    center = state[1:4]
                    print("following player at (%.1f, %.1f, %.1f)" % center, flush=True)

            if center is not None and session.lobby.in_lobby and now - last_send >= SEND_INTERVAL:
                last_send = now
                session.messages.broadcast(
                    walking_state(center, (now - started) * ANGULAR_SPEED), reliable=False, channel=STATE_CHANNEL
                )
            if now - last_report >= 5:
                last_report = now
                print("states received: %d" % received, flush=True)
            time.sleep(1 / 120)


if __name__ == "__main__":
    main()
