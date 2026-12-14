from __future__ import annotations

from . import events
from ._native import LOBBY_CREATED, LOBBY_ENTER
from .constants import RESULT_OK, ChatRoomEnterResponse, LobbyType
from .errors import NotInLobbyError

MAX_LOBBY_MEMBERS = 250
INVALID_API_CALL = 0


class Lobby:
    """The Steam lobby the local player is in. Obtained through :attr:`Session.lobby`.

    At most one create or join request is in flight. Starting another one, or calling
    :meth:`leave`, abandons it; if Steam still completes an abandoned request, the lobby
    is left immediately and no event is reported.
    """

    def __init__(self, api, own_id: int, emit, on_entered) -> None:
        self._api = api
        self._own_id = own_id
        self._emit = emit
        self._on_entered = on_entered
        self.id = 0
        self._request = None
        self._abandoned = set()
        self._expected_lobby = 0
        self._early_entries = set()

    @property
    def in_lobby(self) -> bool:
        return self.id != 0

    @property
    def busy(self) -> bool:
        """True while a create or join request is waiting for Steam."""
        return self._request is not None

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
        self._start(self._api.create_lobby(lobby_type, max_members), LOBBY_CREATED, 0)

    def join(self, lobby_id: int) -> None:
        """Join ``lobby_id``. Completion arrives as ``LobbyEntered`` or ``LobbyEnterFailed``."""
        if lobby_id == self.id or (self._request is not None and self._request[2] == lobby_id):
            return
        self.leave()
        self._start(self._api.join_lobby(lobby_id), LOBBY_ENTER, lobby_id)

    def leave(self) -> None:
        """Leave the current lobby and abandon any pending create or join."""
        self._abandon()
        if not self.in_lobby:
            return
        for member in self.peers():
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

    def _start(self, call: int, kind: int, lobby_id: int) -> None:
        self._early_entries.clear()
        if call == INVALID_API_CALL:
            self._report_failure(kind, lobby_id, None)
            return
        self._request = (call, kind, lobby_id)
        self._expected_lobby = lobby_id

    def _abandon(self) -> None:
        if self._request is not None:
            self._abandoned.add(self._request[0])
        self._request = None
        self._expected_lobby = 0

    def _call_completed(self, call: int, kind: int, result) -> None:
        if call in self._abandoned:
            self._abandoned.discard(call)
            self._leave_abandoned(kind, result)
            return
        if self._request is None or self._request[0] != call:
            return
        lobby_id = self._request[2]
        self._request = None
        if kind == LOBBY_CREATED:
            self._created(result)
        elif result is None or result[1] != ChatRoomEnterResponse.SUCCESS:
            self._expected_lobby = 0
            self._report_failure(kind, lobby_id, result)
        else:
            self._enter(result[0])

    def _entry_callback(self, lobby_id: int, response: int) -> None:
        if response != ChatRoomEnterResponse.SUCCESS or lobby_id == self.id:
            return
        if lobby_id == self._expected_lobby:
            self._enter(lobby_id)
        else:
            self._early_entries.add(lobby_id)

    def _created(self, result) -> None:
        if result is None or result[0] != RESULT_OK:
            self._expected_lobby = 0
            self._report_failure(LOBBY_CREATED, 0, result)
            return
        lobby_id = result[1]
        self._emit(events.LobbyCreated(lobby_id))
        if lobby_id in self._early_entries:
            self._enter(lobby_id)
        else:
            self._expected_lobby = lobby_id

    def _enter(self, lobby_id: int) -> None:
        self.id = lobby_id
        self._expected_lobby = 0
        self._early_entries.clear()
        self._on_entered(lobby_id)

    def _leave_abandoned(self, kind: int, result) -> None:
        if result is None:
            return
        if kind == LOBBY_CREATED and result[0] == RESULT_OK:
            self._api.leave_lobby(result[1])
        elif kind == LOBBY_ENTER and result[1] == ChatRoomEnterResponse.SUCCESS:
            self._api.leave_lobby(result[0])

    def _report_failure(self, kind: int, lobby_id: int, result) -> None:
        if kind == LOBBY_CREATED:
            self._emit(events.LobbyCreateFailed(None if result is None else result[0]))
        else:
            response = ChatRoomEnterResponse.ERROR if result is None else result[1]
            self._emit(events.LobbyEnterFailed(lobby_id, response))

    def _require(self) -> None:
        if not self.in_lobby:
            raise NotInLobbyError("Not in a lobby")
