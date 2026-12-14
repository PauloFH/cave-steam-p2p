from __future__ import annotations

CONNECT_LOBBY_FLAG = "+connect_lobby"


def parse_connect_lobby(command_line: str) -> int:
    """Return the lobby id passed by Steam when the game is started from an invite, or 0."""
    parts = command_line.split()
    for index, part in enumerate(parts[:-1]):
        if part == CONNECT_LOBBY_FLAG and parts[index + 1].isdigit():
            return int(parts[index + 1])
    return 0
