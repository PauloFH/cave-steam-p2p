from __future__ import annotations

import ctypes
import sys

IS_WINDOWS = sys.platform.startswith("win")

# Steamworks packs callback structs to 8 bytes on Windows and 4 bytes on Linux and macOS.
CALLBACK_PACK = 8 if IS_WINDOWS else 4

LOBBY_JOIN_REQUESTED = 333
LOBBY_ENTER = 504
LOBBY_CHAT_UPDATE = 506
LOBBY_CREATED = 513
API_CALL_COMPLETED = 703
SESSION_REQUEST = 1251
SESSION_FAILED = 1252


class CallbackMsg(ctypes.Structure):
    _fields_ = [
        ("user", ctypes.c_int32),
        ("callback", ctypes.c_int32),
        ("param", ctypes.c_void_p),
        ("param_size", ctypes.c_int32),
    ]


class SteamNetworkingIdentity(ctypes.Structure):
    _pack_ = 1
    _fields_ = [
        ("type", ctypes.c_int32),
        ("size", ctypes.c_int32),
        ("data", ctypes.c_uint8 * 128),
    ]


class SteamNetworkingMessage(ctypes.Structure):
    _fields_ = [
        ("data", ctypes.c_void_p),
        ("size", ctypes.c_int32),
        ("connection", ctypes.c_uint32),
        ("peer", SteamNetworkingIdentity),
        ("connection_user_data", ctypes.c_int64),
        ("time_received", ctypes.c_int64),
        ("message_number", ctypes.c_int64),
        ("free_data", ctypes.c_void_p),
        ("release", ctypes.c_void_p),
        ("channel", ctypes.c_int32),
    ]


class CallbackTypes:
    """ctypes mirrors of the Steamworks callback structs for a given packing."""

    def __init__(self, pack: int) -> None:
        self.pack = pack
        self.LobbyCreated = self._define("LobbyCreated", [
            ("result", ctypes.c_int32),
            ("lobby", ctypes.c_uint64),
        ])
        self.LobbyEnter = self._define("LobbyEnter", [
            ("lobby", ctypes.c_uint64),
            ("chat_permissions", ctypes.c_uint32),
            ("locked", ctypes.c_bool),
            ("response", ctypes.c_uint32),
        ])
        self.LobbyChatUpdate = self._define("LobbyChatUpdate", [
            ("lobby", ctypes.c_uint64),
            ("user_changed", ctypes.c_uint64),
            ("making_change", ctypes.c_uint64),
            ("state_change", ctypes.c_uint32),
        ])
        self.GameLobbyJoinRequested = self._define("GameLobbyJoinRequested", [
            ("lobby", ctypes.c_uint64),
            ("friend", ctypes.c_uint64),
        ])
        self.SteamAPICallCompleted = self._define("SteamAPICallCompleted", [
            ("call", ctypes.c_uint64),
            ("callback", ctypes.c_int32),
            ("param_size", ctypes.c_uint32),
        ])
        self.SessionFailed = self._define("SessionFailed", [
            ("identity", SteamNetworkingIdentity),
            ("user_data", ctypes.c_int64),
            ("listen_socket", ctypes.c_uint32),
            ("remote_address", ctypes.c_uint8 * 18),
            ("padding", ctypes.c_uint16),
            ("pop_remote", ctypes.c_uint32),
            ("pop_relay", ctypes.c_uint32),
            ("state", ctypes.c_int32),
            ("end_reason", ctypes.c_int32),
            ("end_debug", ctypes.c_char * 128),
        ])
        self.by_id = {
            LOBBY_CREATED: self.LobbyCreated,
            LOBBY_ENTER: self.LobbyEnter,
        }

    def _define(self, name: str, fields: list) -> type:
        return type(name, (ctypes.Structure,), {"_pack_": self.pack, "_fields_": fields})


CALLBACKS = CallbackTypes(CALLBACK_PACK)
