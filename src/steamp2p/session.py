from __future__ import annotations

from . import events
from ._native import (
    API_CALL_COMPLETED,
    LOBBY_CHAT_UPDATE,
    LOBBY_ENTER,
    LOBBY_JOIN_REQUESTED,
    SESSION_FAILED,
    SESSION_REQUEST,
    SteamApi,
)
from .constants import MemberStateChange
from .errors import SteamP2PError
from .launch import parse_connect_lobby
from .lobby import Lobby
from .messaging import Messages

MAX_DEFERRED_REQUESTS = 64


class Session:
    """Entry point: one Steam connection with a lobby and P2P messaging.

    Only one session may be active per process. Create it once, call :meth:`update`
    every frame and :meth:`shutdown` when done::

        session = Session()
        session.lobby.create(max_members=4)
        for event in session.update():
            ...
    """

    _current = None

    def __init__(self, library_path: str | None = None, auto_join_invites: bool = True, api=None) -> None:
        if Session._current is not None:
            raise SteamP2PError("Another Session is already active in this process; shut it down first")
        self._api = api if api is not None else SteamApi.load(library_path)
        self._api.init()
        Session._current = self
        try:
            self._setup(auto_join_invites)
        except BaseException:
            Session._current = None
            self._api.shutdown()
            raise

    def _setup(self, auto_join_invites: bool) -> None:
        self._events = []
        self._deferred_requests = set()
        self._active = True
        self.auto_join_invites = auto_join_invites
        self.steam_id = self._api.steam_id()
        self.lobby = Lobby(self._api, self.steam_id, self._events.append, self._on_entered)
        self.messages = Messages(self._api, self.lobby, self.steam_id)
        self._handlers = {
            API_CALL_COMPLETED: self.lobby._call_completed,
            LOBBY_ENTER: self.lobby._entry_callback,
            LOBBY_CHAT_UPDATE: self._on_member_change,
            LOBBY_JOIN_REQUESTED: self._on_invite_accepted,
            SESSION_REQUEST: self._on_session_request,
            SESSION_FAILED: self._on_session_failed,
        }
        launch_lobby = parse_connect_lobby(self._api.launch_command_line())
        if launch_lobby:
            self.lobby.join(launch_lobby)

    @property
    def active(self) -> bool:
        return self._active

    @property
    def persona_name(self) -> str:
        return self._api.persona_name()

    def update(self) -> list:
        """Process pending Steam callbacks and return the events they produced."""
        if not self._active:
            return []
        for callback_id, values in self._api.callbacks():
            handler = self._handlers.get(callback_id)
            if handler is not None:
                handler(*values)
        produced = list(self._events)
        del self._events[:]
        return produced

    def shutdown(self) -> None:
        """Leave the lobby and release Steam. Safe to call more than once."""
        if not self._active:
            return
        try:
            self.lobby.leave()
            self._api.shutdown()
        finally:
            self._deferred_requests.clear()
            self._active = False
            if Session._current is self:
                Session._current = None

    def __enter__(self) -> "Session":
        return self

    def __exit__(self, *exc_info) -> None:
        self.shutdown()

    def _on_entered(self, lobby_id: int) -> None:
        self._events.append(events.LobbyEntered(lobby_id))
        self._accept_deferred()

    def _on_member_change(self, lobby_id: int, steam_id: int, state_change: int) -> None:
        if lobby_id != self.lobby.id or steam_id == self.steam_id:
            return
        if state_change & MemberStateChange.ENTERED:
            self._events.append(events.MemberJoined(lobby_id, steam_id))
            self._accept_deferred()
        else:
            self._deferred_requests.discard(steam_id)
            self._api.close_session(steam_id)
            self._events.append(events.MemberLeft(lobby_id, steam_id, state_change))

    def _on_invite_accepted(self, lobby_id: int, friend_id: int) -> None:
        self._events.append(events.InviteAccepted(lobby_id, friend_id))
        if self.auto_join_invites:
            self.lobby.join(lobby_id)

    def _on_session_request(self, steam_id: int) -> None:
        if steam_id in self.lobby.members():
            self._api.accept_session(steam_id)
        elif len(self._deferred_requests) < MAX_DEFERRED_REQUESTS:
            self._deferred_requests.add(steam_id)

    def _accept_deferred(self) -> None:
        if not self._deferred_requests:
            return
        members = set(self.lobby.members())
        for steam_id in sorted(self._deferred_requests & members):
            self._deferred_requests.discard(steam_id)
            self._api.accept_session(steam_id)

    def _on_session_failed(self, steam_id: int, end_reason: int, debug: str) -> None:
        self._events.append(events.PeerSessionFailed(steam_id, end_reason, debug))
