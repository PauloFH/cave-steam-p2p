import ctypes
import unittest

from steamp2p._native.structs import (
    CallbackMsg,
    CallbackTypes,
    SteamNetworkingIdentity,
    SteamNetworkingMessage,
)


def offset(struct, field):
    return getattr(struct, field).offset


class LayoutTest(unittest.TestCase):
    """Offsets must match the Steamworks headers on both supported packings."""

    def test_layouts_independent_of_packing(self):
        self.assertEqual(ctypes.sizeof(SteamNetworkingIdentity), 136)
        self.assertEqual(offset(CallbackMsg, "param"), 8)
        self.assertEqual(offset(SteamNetworkingMessage, "peer"), 16)
        self.assertEqual(offset(SteamNetworkingMessage, "connection_user_data"), 152)
        self.assertEqual(offset(SteamNetworkingMessage, "channel"), 192)

    def test_windows_packing(self):
        types = CallbackTypes(8)
        self.assertEqual(offset(types.LobbyCreated, "lobby"), 8)
        self.assertEqual(ctypes.sizeof(types.LobbyCreated), 16)
        self._assert_common(types)

    def test_linux_packing(self):
        types = CallbackTypes(4)
        self.assertEqual(offset(types.LobbyCreated, "lobby"), 4)
        self.assertEqual(ctypes.sizeof(types.LobbyCreated), 12)
        self._assert_common(types)

    def _assert_common(self, types):
        self.assertEqual(offset(types.LobbyEnter, "chat_permissions"), 8)
        self.assertEqual(offset(types.LobbyEnter, "locked"), 12)
        self.assertEqual(offset(types.LobbyEnter, "response"), 16)
        self.assertEqual(offset(types.LobbyChatUpdate, "state_change"), 24)
        self.assertEqual(offset(types.GameLobbyJoinRequested, "friend"), 8)
        self.assertEqual(offset(types.SteamAPICallCompleted, "callback"), 8)
        self.assertEqual(offset(types.SteamAPICallCompleted, "param_size"), 12)
        self.assertEqual(offset(types.SessionFailed, "user_data"), 136)
        self.assertEqual(offset(types.SessionFailed, "end_reason"), 180)
        self.assertEqual(offset(types.SessionFailed, "end_debug"), 184)


if __name__ == "__main__":
    unittest.main()
