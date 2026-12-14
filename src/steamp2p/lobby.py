from __future__ import annotations

from ._native import LOBBY_CREATED, LOBBY_ENTER
from .constants import LobbyType
from .errors import NotInLobbyError

MAX_LOBBY_MEMBERS = 250


class Lobby:
    """The Steam lobby the local player is in. Obtained through :attr:`Session.lobby`."""

    def __init__(self, api, own_id: int, track_call) -> None:
        self._api = api
        self._own_id = own_id
        self._track_call = track_call
        self.id = 0

    @property
    def in_lobby(self) -> bool:
        return self.id != 0

    @property
    def owner(self) -> int:
        return self._api.lobby_owner(self.id) if self.in_lobby else 0

    @property
    def is_owner(self) -> bool:
        return self.in_lobby and self.owner == self._own_id

    def create(self, max_members: int = 4, lobby_type: int = LobbyType.FRIENDS_ONLY) -> None:
        """Ask Steam for a new lobby. Completion arrives as ``LobbyCreated`` and ``LobbyEntered``."""
        if not 1 <= max_members <= MAX_LOBBY_MEMBERS:
            raise ValueError("max_members must be between 1 and %d" % MAX_LOBBY_MEMBERS)
        self.leave()
        self._track_call(self._api.create_lobby(lobby_type, max_members), LOBBY_CREATED, 0)

    def join(self, lobby_id: int) -> None:
        """Join ``lobby_id``. Completion arrives as ``LobbyEntered`` or ``LobbyEnterFailed``."""
        if lobby_id == self.id:
            return
        self.leave()
        self._track_call(self._api.join_lobby(lobby_id), LOBBY_ENTER, lobby_id)

    def leave(self) -> None:
        if not self.in_lobby:
            return
        for member in self.members():
            if member != self._own_id:
                self._api.close_session(member)
        self._api.leave_lobby(self.id)
        self.id = 0

    def members(self) -> list:
        return self._api.lobby_members(self.id) if self.in_lobby else []

    def peers(self) -> list:
        """Lobby members other than the local player."""
        return [member for member in self.members() if member != self._own_id]

    def member_name(self, steam_id: int) -> str:
        if steam_id == self._own_id:
            return self._api.persona_name()
        return self._api.friend_persona_name(steam_id)

    def invite_friends(self) -> None:
        """Open the Steam overlay invite dialog for this lobby."""
        self._require()
        self._api.open_invite_dialog(self.id)

    def set_data(self, key: str, value: str) -> bool:
        self._require()
        return self._api.set_lobby_data(self.id, key, str(value))

    def get_data(self, key: str) -> str:
        self._require()
        return self._api.lobby_data(self.id, key)

    def set_joinable(self, joinable: bool) -> bool:
        self._require()
        return self._api.set_lobby_joinable(self.id, bool(joinable))

    def _entered(self, lobby_id: int) -> None:
        self.id = lobby_id

    def _require(self) -> None:
        if not self.in_lobby:
            raise NotInLobbyError("Not in a lobby")
