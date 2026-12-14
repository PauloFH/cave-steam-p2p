"""Peer-to-peer multiplayer over Steam lobbies and relays for Cave Engine."""

from .constants import ChatRoomEnterResponse, LobbyType, MemberStateChange
from .errors import NotInLobbyError, SteamInitError, SteamLibraryError, SteamP2PError
from .events import (
    Event,
    InviteAccepted,
    LobbyCreated,
    LobbyCreateFailed,
    LobbyEntered,
    LobbyEnterFailed,
    MemberJoined,
    MemberLeft,
    Message,
    PeerSessionFailed,
)
from .lobby import Lobby
from .messaging import Messages
from .session import Session

__version__ = "0.1.0"

__all__ = [
    "ChatRoomEnterResponse",
    "Event",
    "InviteAccepted",
    "Lobby",
    "LobbyCreateFailed",
    "LobbyCreated",
    "LobbyEnterFailed",
    "LobbyEntered",
    "LobbyType",
    "MemberJoined",
    "MemberLeft",
    "MemberStateChange",
    "Message",
    "Messages",
    "NotInLobbyError",
    "PeerSessionFailed",
    "Session",
    "SteamInitError",
    "SteamLibraryError",
    "SteamP2PError",
    "__version__",
]
