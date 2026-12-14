from __future__ import annotations

import ctypes

from ..errors import SteamInitError, SteamLibraryError
from .library import load_library, process_command_line
from .structs import (
    API_CALL_COMPLETED,
    CALLBACKS,
    LOBBY_CHAT_UPDATE,
    LOBBY_CREATED,
    LOBBY_ENTER,
    LOBBY_JOIN_REQUESTED,
    SESSION_FAILED,
    SESSION_REQUEST,
    CallbackMsg,
    SteamNetworkingIdentity,
    SteamNetworkingMessage,
)

_P = ctypes.c_void_p
_U64 = ctypes.c_uint64
_INT = ctypes.c_int
_BOOL = ctypes.c_bool
_STR = ctypes.c_char_p
_PIPE = ctypes.c_int32

_FUNCTIONS = {
    "SteamAPI_Shutdown": (None, []),
    "SteamAPI_GetHSteamPipe": (_PIPE, []),
    "SteamAPI_ManualDispatch_Init": (None, []),
    "SteamAPI_ManualDispatch_RunFrame": (None, [_PIPE]),
    "SteamAPI_ManualDispatch_GetNextCallback": (_BOOL, [_PIPE, ctypes.POINTER(CallbackMsg)]),
    "SteamAPI_ManualDispatch_FreeLastCallback": (None, [_PIPE]),
    "SteamAPI_ManualDispatch_GetAPICallResult": (
        _BOOL, [_PIPE, _U64, _P, _INT, _INT, ctypes.POINTER(_BOOL)]
    ),
    "SteamAPI_ISteamUser_GetSteamID": (_U64, [_P]),
    "SteamAPI_ISteamFriends_GetPersonaName": (_STR, [_P]),
    "SteamAPI_ISteamFriends_GetFriendPersonaName": (_STR, [_P, _U64]),
    "SteamAPI_ISteamFriends_ActivateGameOverlayInviteDialog": (None, [_P, _U64]),
    "SteamAPI_ISteamApps_GetLaunchCommandLine": (_INT, [_P, _STR, _INT]),
    "SteamAPI_ISteamMatchmaking_CreateLobby": (_U64, [_P, _INT, _INT]),
    "SteamAPI_ISteamMatchmaking_JoinLobby": (_U64, [_P, _U64]),
    "SteamAPI_ISteamMatchmaking_LeaveLobby": (None, [_P, _U64]),
    "SteamAPI_ISteamMatchmaking_GetLobbyOwner": (_U64, [_P, _U64]),
    "SteamAPI_ISteamMatchmaking_GetNumLobbyMembers": (_INT, [_P, _U64]),
    "SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex": (_U64, [_P, _U64, _INT]),
    "SteamAPI_ISteamMatchmaking_SetLobbyData": (_BOOL, [_P, _U64, _STR, _STR]),
    "SteamAPI_ISteamMatchmaking_GetLobbyData": (_STR, [_P, _U64, _STR]),
    "SteamAPI_ISteamMatchmaking_SetLobbyJoinable": (_BOOL, [_P, _U64, _BOOL]),
    "SteamAPI_SteamNetworkingIdentity_SetSteamID64": (None, [_P, _U64]),
    "SteamAPI_SteamNetworkingIdentity_GetSteamID64": (_U64, [_P]),
    "SteamAPI_ISteamNetworkingMessages_SendMessageToUser": (_INT, [_P, _P, _STR, ctypes.c_uint32, _INT, _INT]),
    "SteamAPI_ISteamNetworkingMessages_ReceiveMessagesOnChannel": (_INT, [_P, _INT, _P, _INT]),
    "SteamAPI_ISteamNetworkingMessages_AcceptSessionWithUser": (_BOOL, [_P, _P]),
    "SteamAPI_ISteamNetworkingMessages_CloseSessionWithUser": (_BOOL, [_P, _P]),
    "SteamAPI_SteamNetworkingMessage_t_Release": (None, [_P]),
}

_INTERFACES = {
    "user": ("SteamAPI_SteamUser_v023", "SteamAPI_SteamUser_v022", "SteamAPI_SteamUser_v021"),
    "friends": ("SteamAPI_SteamFriends_v018", "SteamAPI_SteamFriends_v017"),
    "apps": ("SteamAPI_SteamApps_v009", "SteamAPI_SteamApps_v008"),
    "matchmaking": ("SteamAPI_SteamMatchmaking_v009",),
    "messages": ("SteamAPI_SteamNetworkingMessages_SteamAPI_v002",),
}

SEND_RELIABLE = 8
SEND_AUTO_RESTART_BROKEN_SESSION = 32


class SteamApi:
    """Thin wrapper over the Steamworks flat C API used by :class:`steamp2p.Session`."""

    def __init__(self, library: ctypes.CDLL) -> None:
        self._lib = library
        self._fn = {}
        for name, (restype, argtypes) in _FUNCTIONS.items():
            self._fn[name] = self._bind(name, restype, argtypes)
        self._accessors = {key: self._resolve_accessor(names) for key, names in _INTERFACES.items()}
        self._interfaces = {}
        self._pipe = 0

    @classmethod
    def load(cls, path: str | None = None) -> "SteamApi":
        return cls(load_library(path))

    def _bind(self, name: str, restype, argtypes: list):
        try:
            function = getattr(self._lib, name)
        except AttributeError:
            raise SteamLibraryError("Steamworks library does not export %s" % name) from None
        function.restype = restype
        function.argtypes = argtypes
        return function

    def _resolve_accessor(self, names: tuple):
        for name in names:
            if hasattr(self._lib, name):
                return self._bind(name, _P, [])
        raise SteamLibraryError("Steamworks library exports none of: %s" % ", ".join(names))

    def _interface(self, key: str) -> int:
        pointer = self._interfaces.get(key)
        if not pointer:
            pointer = self._accessors[key]()
            if not pointer:
                raise SteamLibraryError("Steam returned no %s interface" % key)
            self._interfaces[key] = pointer
        return pointer

    def init(self) -> None:
        if hasattr(self._lib, "SteamAPI_InitFlat"):
            init_flat = self._bind("SteamAPI_InitFlat", _INT, [ctypes.c_char_p])
            message = ctypes.create_string_buffer(1024)
            code = init_flat(message)
            if code != 0:
                raise SteamInitError(code, message.value.decode("utf-8", "replace"))
        elif not self._bind("SteamAPI_Init", _BOOL, [])():
            raise SteamInitError(-1, "SteamAPI_Init returned false")
        self._fn["SteamAPI_ManualDispatch_Init"]()
        self._pipe = self._fn["SteamAPI_GetHSteamPipe"]()
        for key in _INTERFACES:
            self._interface(key)

    def shutdown(self) -> None:
        self._fn["SteamAPI_Shutdown"]()
        self._interfaces.clear()

    def callbacks(self) -> list:
        """Drain pending callbacks and return ``(callback_id, values)`` for those this library handles.

        Every native buffer is decoded into plain Python values and released before this returns,
        so callers never run Steam calls while a callback is held. ``API_CALL_COMPLETED`` entries
        carry ``(call, callback_id, result)``, where ``result`` is what :meth:`_call_result` returns.
        """
        self._fn["SteamAPI_ManualDispatch_RunFrame"](self._pipe)
        message = CallbackMsg()
        next_callback = self._fn["SteamAPI_ManualDispatch_GetNextCallback"]
        decoded = []
        while next_callback(self._pipe, ctypes.byref(message)):
            try:
                values = self._decode(message.callback, message.param)
            finally:
                self._fn["SteamAPI_ManualDispatch_FreeLastCallback"](self._pipe)
            if values is not None:
                decoded.append((message.callback, values))
        return decoded

    def _decode(self, callback_id: int, param: int):
        if callback_id == API_CALL_COMPLETED:
            completed = CALLBACKS.SteamAPICallCompleted.from_address(param)
            if completed.callback not in CALLBACKS.by_id:
                return None
            return completed.call, completed.callback, self._call_result(completed.call, completed.callback)
        if callback_id == LOBBY_ENTER:
            enter = CALLBACKS.LobbyEnter.from_address(param)
            return enter.lobby, enter.response
        if callback_id == LOBBY_CHAT_UPDATE:
            update = CALLBACKS.LobbyChatUpdate.from_address(param)
            return update.lobby, update.user_changed, update.state_change
        if callback_id == LOBBY_JOIN_REQUESTED:
            request = CALLBACKS.GameLobbyJoinRequested.from_address(param)
            return request.lobby, request.friend
        if callback_id == SESSION_REQUEST:
            return (self._identity_steam_id(param),)
        if callback_id == SESSION_FAILED:
            info = CALLBACKS.SessionFailed.from_address(param)
            steam_id = self._identity_steam_id(ctypes.addressof(info.identity))
            return steam_id, info.end_reason, _text(info.end_debug)
        return None

    def _call_result(self, call: int, callback_id: int):
        """Decode the result of an async call, or return None if Steam reports a failure.

        ``LOBBY_CREATED`` gives ``(result, lobby_id)``; ``LOBBY_ENTER`` gives ``(lobby_id, response)``.
        """
        struct = CALLBACKS.by_id[callback_id]()
        failed = _BOOL()
        ok = self._fn["SteamAPI_ManualDispatch_GetAPICallResult"](
            self._pipe, call, ctypes.byref(struct), ctypes.sizeof(struct), callback_id, ctypes.byref(failed)
        )
        if not ok or failed.value:
            return None
        if callback_id == LOBBY_CREATED:
            return struct.result, struct.lobby
        return struct.lobby, struct.response

    def steam_id(self) -> int:
        return self._fn["SteamAPI_ISteamUser_GetSteamID"](self._interface("user"))

    def persona_name(self) -> str:
        return _text(self._fn["SteamAPI_ISteamFriends_GetPersonaName"](self._interface("friends")))

    def friend_persona_name(self, steam_id: int) -> str:
        name = self._fn["SteamAPI_ISteamFriends_GetFriendPersonaName"](self._interface("friends"), steam_id)
        return _text(name)

    def open_invite_dialog(self, lobby_id: int) -> None:
        self._fn["SteamAPI_ISteamFriends_ActivateGameOverlayInviteDialog"](self._interface("friends"), lobby_id)

    def launch_command_line(self) -> str:
        """Steam launch arguments followed by the process command line."""
        buffer = ctypes.create_string_buffer(1024)
        self._fn["SteamAPI_ISteamApps_GetLaunchCommandLine"](self._interface("apps"), buffer, len(buffer))
        return "%s %s" % (_text(buffer.value), process_command_line())

    def create_lobby(self, lobby_type: int, max_members: int) -> int:
        return self._fn["SteamAPI_ISteamMatchmaking_CreateLobby"](
            self._interface("matchmaking"), lobby_type, max_members
        )

    def join_lobby(self, lobby_id: int) -> int:
        return self._fn["SteamAPI_ISteamMatchmaking_JoinLobby"](self._interface("matchmaking"), lobby_id)

    def leave_lobby(self, lobby_id: int) -> None:
        self._fn["SteamAPI_ISteamMatchmaking_LeaveLobby"](self._interface("matchmaking"), lobby_id)

    def lobby_owner(self, lobby_id: int) -> int:
        return self._fn["SteamAPI_ISteamMatchmaking_GetLobbyOwner"](self._interface("matchmaking"), lobby_id)

    def lobby_members(self, lobby_id: int) -> list:
        matchmaking = self._interface("matchmaking")
        count = self._fn["SteamAPI_ISteamMatchmaking_GetNumLobbyMembers"](matchmaking, lobby_id)
        member = self._fn["SteamAPI_ISteamMatchmaking_GetLobbyMemberByIndex"]
        return [member(matchmaking, lobby_id, index) for index in range(count)]

    def set_lobby_data(self, lobby_id: int, key: str, value: str) -> bool:
        return self._fn["SteamAPI_ISteamMatchmaking_SetLobbyData"](
            self._interface("matchmaking"), lobby_id, key.encode("utf-8"), value.encode("utf-8")
        )

    def lobby_data(self, lobby_id: int, key: str) -> str:
        value = self._fn["SteamAPI_ISteamMatchmaking_GetLobbyData"](
            self._interface("matchmaking"), lobby_id, key.encode("utf-8")
        )
        return _text(value)

    def set_lobby_joinable(self, lobby_id: int, joinable: bool) -> bool:
        return self._fn["SteamAPI_ISteamMatchmaking_SetLobbyJoinable"](
            self._interface("matchmaking"), lobby_id, joinable
        )

    def send_message(self, steam_id: int, data: bytes, reliable: bool, channel: int) -> int:
        flags = SEND_AUTO_RESTART_BROKEN_SESSION | (SEND_RELIABLE if reliable else 0)
        identity = self._identity(steam_id)
        return self._fn["SteamAPI_ISteamNetworkingMessages_SendMessageToUser"](
            self._interface("messages"), ctypes.byref(identity), data, len(data), flags, channel
        )

    def receive_messages(self, channel: int, limit: int) -> list:
        """Return ``(sender, data, channel)`` tuples, releasing the native buffers."""
        pointers = (ctypes.c_void_p * limit)()
        count = self._fn["SteamAPI_ISteamNetworkingMessages_ReceiveMessagesOnChannel"](
            self._interface("messages"), channel, pointers, limit
        )
        received = []
        for index in range(max(count, 0)):
            message = SteamNetworkingMessage.from_address(pointers[index])
            sender = self._identity_steam_id(ctypes.addressof(message.peer))
            received.append((sender, ctypes.string_at(message.data, message.size), message.channel))
            self._fn["SteamAPI_SteamNetworkingMessage_t_Release"](pointers[index])
        return received

    def accept_session(self, steam_id: int) -> bool:
        identity = self._identity(steam_id)
        return self._fn["SteamAPI_ISteamNetworkingMessages_AcceptSessionWithUser"](
            self._interface("messages"), ctypes.byref(identity)
        )

    def close_session(self, steam_id: int) -> bool:
        identity = self._identity(steam_id)
        return self._fn["SteamAPI_ISteamNetworkingMessages_CloseSessionWithUser"](
            self._interface("messages"), ctypes.byref(identity)
        )

    def _identity_steam_id(self, identity_address: int) -> int:
        return self._fn["SteamAPI_SteamNetworkingIdentity_GetSteamID64"](identity_address)

    def _identity(self, steam_id: int) -> SteamNetworkingIdentity:
        identity = SteamNetworkingIdentity()
        self._fn["SteamAPI_SteamNetworkingIdentity_SetSteamID64"](ctypes.byref(identity), steam_id)
        return identity


def _text(value) -> str:
    return value.decode("utf-8", "replace") if value else ""
