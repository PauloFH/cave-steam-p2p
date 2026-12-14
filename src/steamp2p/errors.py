from __future__ import annotations


class SteamP2PError(Exception):
    """Base class for every error raised by steamp2p."""


class SteamLibraryError(SteamP2PError):
    """The Steamworks library could not be loaded or is missing a required export."""


class SteamInitError(SteamP2PError):
    """Steam refused to initialize, usually because the client is not running."""

    def __init__(self, code: int, message: str) -> None:
        super().__init__("Steam initialization failed (%d): %s" % (code, message))
        self.code = code
        self.message = message


class NotInLobbyError(SteamP2PError):
    """The operation requires the local player to be inside a lobby."""
