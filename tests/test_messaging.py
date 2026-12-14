import unittest

from fake_api import FRIEND_ID, OWN_ID, STRANGER_ID, FakeSteamApi
from test_session import SessionTestCase, hosted_session

import steamp2p
from steamp2p.constants import MAX_MESSAGE_SIZE


class SendTest(SessionTestCase):
    def test_send_returns_true_when_accepted(self):
        session, api = hosted_session()
        self.assertTrue(session.messages.send(FRIEND_ID, b"hi", reliable=False, channel=2))
        self.assertEqual(api.sent, [(FRIEND_ID, b"hi", False, 2)])

    def test_send_returns_false_when_steam_refuses(self):
        session, api = hosted_session()
        api.send_result = 2
        self.assertFalse(session.messages.send(FRIEND_ID, b"hi"))

    def test_accepts_bytearray_and_memoryview(self):
        session, api = hosted_session()
        session.messages.send(FRIEND_ID, bytearray(b"ab"))
        session.messages.send(FRIEND_ID, memoryview(b"cd"))
        self.assertEqual([item[1] for item in api.sent], [b"ab", b"cd"])

    def test_rejects_invalid_payloads(self):
        session, _ = hosted_session()
        with self.assertRaises(ValueError):
            session.messages.send(OWN_ID, b"me")
        with self.assertRaises(ValueError):
            session.messages.send(FRIEND_ID, b"")
        with self.assertRaises(ValueError):
            session.messages.send(FRIEND_ID, bytes(MAX_MESSAGE_SIZE + 1))


class BroadcastTest(SessionTestCase):
    def test_broadcast_skips_self_and_counts_accepted(self):
        session, api = hosted_session()
        api.member_joins(FRIEND_ID)
        api.member_joins(STRANGER_ID)
        session.update()

        self.assertEqual(session.messages.broadcast(b"go"), 2)
        self.assertEqual(sorted(item[0] for item in api.sent), [FRIEND_ID, STRANGER_ID])

    def test_broadcast_outside_lobby_sends_nothing(self):
        session = steamp2p.Session(api=FakeSteamApi())
        self.assertEqual(session.messages.broadcast(b"go"), 0)


class ReceiveTest(SessionTestCase):
    def test_receive_returns_messages_for_channel(self):
        session, api = hosted_session()
        api.inbox = [(FRIEND_ID, b"a", 0), (FRIEND_ID, b"b", 1), (FRIEND_ID, b"c", 0)]

        self.assertEqual(
            session.messages.receive(),
            [steamp2p.Message(FRIEND_ID, b"a", 0), steamp2p.Message(FRIEND_ID, b"c", 0)],
        )
        self.assertEqual(session.messages.receive(channel=1), [steamp2p.Message(FRIEND_ID, b"b", 1)])
        self.assertEqual(session.messages.receive(), [])

    def test_receive_limit_must_be_positive(self):
        session, _ = hosted_session()
        with self.assertRaises(ValueError):
            session.messages.receive(limit=0)


if __name__ == "__main__":
    unittest.main()
