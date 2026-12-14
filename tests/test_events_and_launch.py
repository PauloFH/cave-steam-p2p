import unittest

import steamp2p
from steamp2p.launch import parse_connect_lobby


class EventTest(unittest.TestCase):
    def test_equality_and_hash(self):
        self.assertEqual(steamp2p.LobbyEntered(1), steamp2p.LobbyEntered(1))
        self.assertNotEqual(steamp2p.LobbyEntered(1), steamp2p.LobbyEntered(2))
        self.assertNotEqual(steamp2p.LobbyEntered(1), steamp2p.LobbyCreated(1))
        self.assertEqual(len({steamp2p.LobbyEntered(1), steamp2p.LobbyEntered(1)}), 1)

    def test_repr_lists_fields(self):
        self.assertEqual(repr(steamp2p.MemberJoined(1, 2)), "MemberJoined(lobby_id=1, steam_id=2)")

    def test_wrong_arity_raises(self):
        with self.assertRaises(TypeError):
            steamp2p.MemberJoined(1)

    def test_message_value_semantics(self):
        self.assertEqual(steamp2p.Message(1, b"x", 0), steamp2p.Message(1, b"x", 0))
        self.assertNotEqual(steamp2p.Message(1, b"x", 0), steamp2p.Message(1, b"x", 1))


class LaunchTest(unittest.TestCase):
    def test_parses_connect_lobby(self):
        self.assertEqual(parse_connect_lobby("+connect_lobby 123"), 123)
        self.assertEqual(parse_connect_lobby("-windowed +connect_lobby 99 -foo"), 99)

    def test_ignores_missing_or_invalid_ids(self):
        self.assertEqual(parse_connect_lobby(""), 0)
        self.assertEqual(parse_connect_lobby("+connect_lobby"), 0)
        self.assertEqual(parse_connect_lobby("+connect_lobby abc"), 0)


if __name__ == "__main__":
    unittest.main()
