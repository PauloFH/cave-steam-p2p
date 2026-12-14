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
        api.fail_call(api.last_call(), steamp2p._native.LOBBY_CREATED)
        self.assertEqual(session.update(), [steamp2p.LobbyCreateFailed(None)])

    def test_entry_callback_before_result_still_reports_in_order(self):
        session, api = new_session()
        session.lobby.create()
        api.complete_create(api.last_call(), entry_first=True)
        self.assertEqual(session.update(), [steamp2p.LobbyCreated(LOBBY_ID), steamp2p.LobbyEntered(LOBBY_ID)])

    def test_second_create_abandons_the_first(self):
        session, api = new_session()
        session.lobby.create()
        first = api.last_call()
        session.lobby.create()
        second = api.last_call()
        self.assertTrue(session.lobby.busy)

        api.complete_create(first, lobby_id=LOBBY_ID)
        api.complete_create(second, lobby_id=LOBBY_ID + 7)
        events = session.update()

        self.assertEqual(events, [steamp2p.LobbyCreated(LOBBY_ID + 7), steamp2p.LobbyEntered(LOBBY_ID + 7)])
        self.assertIn(("leave_lobby", LOBBY_ID), api.calls)
        self.assertEqual(session.lobby.id, LOBBY_ID + 7)
        self.assertFalse(session.lobby.busy)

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

    def test_leave_while_joining_cancels_the_join(self):
        session, api = new_session()
        session.lobby.join(LOBBY_ID)
        session.lobby.leave()
        api.complete_join(api.last_call())

        self.assertEqual(session.update(), [])
        self.assertFalse(session.lobby.in_lobby)
        self.assertIn(("leave_lobby", LOBBY_ID), api.calls)

    def test_failed_join_is_reported_once(self):
        session, api = new_session()
        session.lobby.join(LOBBY_ID)
        api.complete_join(api.last_call(), response=ChatRoomEnterResponse.NOT_ALLOWED)
        self.assertEqual(
            session.update(), [steamp2p.LobbyEnterFailed(LOBBY_ID, ChatRoomEnterResponse.NOT_ALLOWED)]
        )

    def test_unexpected_entry_callback_is_ignored(self):
        session, api = new_session()
        api.queue.append((steamp2p._native.LOBBY_ENTER, (LOBBY_ID, ChatRoomEnterResponse.SUCCESS)))
        self.assertEqual(session.update(), [])
        self.assertFalse(session.lobby.in_lobby)

    def test_joining_the_pending_lobby_again_is_ignored(self):
        session, api = new_session()
        session.lobby.join(LOBBY_ID)
        session.lobby.join(LOBBY_ID)
        self.assertEqual([call for call in api.calls if call[0] == "join_lobby"], [("join_lobby", LOBBY_ID)])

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

    def test_request_before_membership_is_accepted_after_join(self):
        session, api = hosted_session()
        api.session_requested(FRIEND_ID)
        session.update()
        self.assertEqual(api.accepted, [])

        api.member_joins(FRIEND_ID)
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

    def test_failed_setup_releases_steam_and_the_process_slot(self):
        api = FakeSteamApi()

        def broken():
            raise steamp2p.SteamLibraryError("no user interface")

        api.steam_id = broken
        with self.assertRaises(steamp2p.SteamLibraryError):
            steamp2p.Session(api=api)
        self.assertTrue(api.shut_down)
        steamp2p.Session(api=FakeSteamApi()).shutdown()

    def test_context_manager_shuts_down(self):
        with new_session()[0] as session:
            pass
        self.assertFalse(session.active)


if __name__ == "__main__":
    unittest.main()
