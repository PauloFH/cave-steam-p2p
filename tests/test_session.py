import unittest

from fake_api import FRIEND_ID, LOBBY_ID, OWN_ID, STRANGER_ID, FakeSteamApi

import steamp2p
from steamp2p.constants import ChatRoomEnterResponse, LobbyType, MemberStateChange


def new_session(**kwargs):
    api = FakeSteamApi(kwargs.pop("launch_command_line", ""))
    return steamp2p.Session(api=api, **kwargs), api


class SessionTestCase(unittest.TestCase):
    def setUp(self):
        steamp2p.Session._current = None

    def tearDown(self):
        steamp2p.Session._current = None


def hosted_session():
    session, api = new_session()
    session.lobby.create()
    api.complete_create(api.last_call())
    session.update()
    return session, api


class CreateLobbyTest(SessionTestCase):
    def test_create_reports_created_and_entered(self):
        session, api = new_session()
        session.lobby.create(max_members=6, lobby_type=LobbyType.PUBLIC)
        self.assertIn(("create_lobby", LobbyType.PUBLIC, 6), api.calls)

        api.complete_create(api.last_call())
        events = session.update()

        self.assertEqual(events, [steamp2p.LobbyCreated(LOBBY_ID), steamp2p.LobbyEntered(LOBBY_ID)])
        self.assertEqual(session.lobby.id, LOBBY_ID)
        self.assertTrue(session.lobby.is_owner)

    def test_create_failure_reports_result_code(self):
        session, api = new_session()
        session.lobby.create()
        api.complete_create(api.last_call(), result=2)
        self.assertEqual(session.update(), [steamp2p.LobbyCreateFailed(2)])
        self.assertFalse(session.lobby.in_lobby)

    def test_invalid_call_handle_fails_immediately(self):
        session, api = new_session()
        api.create_lobby = lambda lobby_type, max_members: 0
        session.lobby.create()
        self.assertEqual(session.update(), [steamp2p.LobbyCreateFailed(None)])

    def test_missing_call_result_reports_io_failure(self):
        session, api = new_session()
        session.lobby.create()
        api.queue.append((steamp2p._native.API_CALL_COMPLETED, (api.last_call(), 0)))
        self.assertEqual(session.update(), [steamp2p.LobbyCreateFailed(None)])

    def test_rejects_invalid_member_count(self):
        session, _ = new_session()
        with self.assertRaises(ValueError):
            session.lobby.create(max_members=0)
        with self.assertRaises(ValueError):
            session.lobby.create(max_members=251)


class JoinLobbyTest(SessionTestCase):
    def test_join_emits_single_entered_event(self):
        session, api = new_session()
        session.lobby.join(LOBBY_ID)
        api.complete_join(api.last_call())

        self.assertEqual(session.update(), [steamp2p.LobbyEntered(LOBBY_ID)])
        self.assertFalse(session.lobby.is_owner)
        self.assertEqual(session.lobby.peers(), [FRIEND_ID])

    def test_join_failure_reports_response(self):
        session, api = new_session()
        session.lobby.join(LOBBY_ID)
        api.complete_join(api.last_call(), response=ChatRoomEnterResponse.FULL)
        self.assertEqual(session.update(), [steamp2p.LobbyEnterFailed(LOBBY_ID, ChatRoomEnterResponse.FULL)])

    def test_joining_another_lobby_leaves_the_current_one(self):
        session, api = hosted_session()
        session.lobby.join(LOBBY_ID + 1)
        self.assertIn(("leave_lobby", LOBBY_ID), api.calls)
        self.assertFalse(session.lobby.in_lobby)

    def test_launch_command_line_joins_lobby(self):
        _, api = new_session(launch_command_line="+connect_lobby %d" % LOBBY_ID)
        self.assertIn(("join_lobby", LOBBY_ID), api.calls)


class MembersTest(SessionTestCase):
    def test_member_join_and_leave_events(self):
        session, api = hosted_session()
        api.member_joins(FRIEND_ID)
        self.assertEqual(session.update(), [steamp2p.MemberJoined(LOBBY_ID, FRIEND_ID)])

        api.member_leaves(FRIEND_ID, change=MemberStateChange.DISCONNECTED)
        self.assertEqual(
            session.update(),
            [steamp2p.MemberLeft(LOBBY_ID, FRIEND_ID, MemberStateChange.DISCONNECTED)],
        )
        self.assertEqual(api.closed, [FRIEND_ID])

    def test_ignores_updates_about_other_lobbies_and_self(self):
        session, api = hosted_session()
        api.member_joins(FRIEND_ID, lobby_id=LOBBY_ID + 1)
        api.member_joins(OWN_ID)
        self.assertEqual(session.update(), [])

    def test_member_name(self):
        session, _ = hosted_session()
        self.assertEqual(session.lobby.member_name(OWN_ID), "Me")
        self.assertEqual(session.lobby.member_name(FRIEND_ID), "Friend 2")


class InviteTest(SessionTestCase):
    def test_accepted_invite_joins_lobby(self):
        session, api = new_session()
        api.invite_accepted(LOBBY_ID, FRIEND_ID)
        self.assertEqual(session.update(), [steamp2p.InviteAccepted(LOBBY_ID, FRIEND_ID)])
        self.assertIn(("join_lobby", LOBBY_ID), api.calls)

    def test_auto_join_can_be_disabled(self):
        session, api = new_session(auto_join_invites=False)
        api.invite_accepted(LOBBY_ID, FRIEND_ID)
        session.update()
        self.assertNotIn(("join_lobby", LOBBY_ID), api.calls)

    def test_invite_requires_lobby(self):
        session, _ = new_session()
        with self.assertRaises(steamp2p.NotInLobbyError):
            session.lobby.invite_friends()

    def test_invite_opens_overlay(self):
        session, api = hosted_session()
        session.lobby.invite_friends()
        self.assertIn(("open_invite_dialog", LOBBY_ID), api.calls)


class PeerSessionTest(SessionTestCase):
    def test_accepts_sessions_only_from_lobby_members(self):
        session, api = hosted_session()
        api.member_joins(FRIEND_ID)
        api.session_requested(FRIEND_ID)
        api.session_requested(STRANGER_ID)
        session.update()
        self.assertEqual(api.accepted, [FRIEND_ID])

    def test_session_failure_event(self):
        session, api = hosted_session()
        api.session_failed(FRIEND_ID, 4001, "timed out")
        self.assertEqual(session.update(), [steamp2p.PeerSessionFailed(FRIEND_ID, 4001, "timed out")])


class LobbyDataTest(SessionTestCase):
    def test_lobby_data_round_trip(self):
        session, _ = hosted_session()
        self.assertTrue(session.lobby.set_data("mode", 3))
        self.assertEqual(session.lobby.get_data("mode"), "3")

    def test_lobby_data_requires_lobby(self):
        session, _ = new_session()
        with self.assertRaises(steamp2p.NotInLobbyError):
            session.lobby.set_data("mode", "race")


class ShutdownTest(SessionTestCase):
    def test_shutdown_leaves_lobby_once(self):
        session, api = hosted_session()
        api.member_joins(FRIEND_ID)
        session.update()

        session.shutdown()
        session.shutdown()

        self.assertEqual([call for call in api.calls if call[0] == "shutdown"], [("shutdown",)])
        self.assertIn(("leave_lobby", LOBBY_ID), api.calls)
        self.assertEqual(api.closed, [FRIEND_ID])
        self.assertFalse(session.active)
        self.assertEqual(session.update(), [])

    def test_only_one_active_session_per_process(self):
        session, _ = new_session()
        with self.assertRaises(steamp2p.SteamP2PError):
            new_session()
        session.shutdown()
        new_session()[0].shutdown()

    def test_context_manager_shuts_down(self):
        with new_session()[0] as session:
            pass
        self.assertFalse(session.active)


if __name__ == "__main__":
    unittest.main()
