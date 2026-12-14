from steamp2p._native import (
    API_CALL_COMPLETED,
    LOBBY_CHAT_UPDATE,
    LOBBY_CREATED,
    LOBBY_ENTER,
    LOBBY_JOIN_REQUESTED,
    SESSION_FAILED,
    SESSION_REQUEST,
)
from steamp2p.constants import RESULT_OK, ChatRoomEnterResponse, MemberStateChange

OWN_ID = 76561190000000001
FRIEND_ID = 76561190000000002
STRANGER_ID = 76561190000000003
LOBBY_ID = 109000000000000001


class FakeSteamApi:
    """In-memory stand-in for SteamApi that records calls and replays scripted callbacks."""

    def __init__(self, launch_command_line=""):
        self.launch = launch_command_line
        self.queue = []
        self.calls = []
        self.members = {}
        self.owners = {}
        self.lobby_data_store = {}
        self.sent = []
        self.inbox = []
        self.accepted = []
        self.closed = []
        self.next_call = 1000
        self.send_result = RESULT_OK
        self.shut_down = False

    def _record(self, name, *args):
        self.calls.append((name,) + args)

    def _new_call(self):
        self.next_call += 1
        return self.next_call

    def init(self):
        self._record("init")

    def shutdown(self):
        self._record("shutdown")
        self.shut_down = True

    def callbacks(self):
        pending, self.queue = self.queue, []
        return pending

    def steam_id(self):
        return OWN_ID

    def persona_name(self):
        return "Me"

    def friend_persona_name(self, steam_id):
        return "Friend %d" % (steam_id % 10)

    def open_invite_dialog(self, lobby_id):
        self._record("open_invite_dialog", lobby_id)

    def launch_command_line(self):
        return self.launch

    def create_lobby(self, lobby_type, max_members):
        self._record("create_lobby", lobby_type, max_members)
        return self._new_call()

    def join_lobby(self, lobby_id):
        self._record("join_lobby", lobby_id)
        return self._new_call()

    def leave_lobby(self, lobby_id):
        self._record("leave_lobby", lobby_id)

    def lobby_owner(self, lobby_id):
        return self.owners.get(lobby_id, 0)

    def lobby_members(self, lobby_id):
        return list(self.members.get(lobby_id, []))

    def set_lobby_data(self, lobby_id, key, value):
        self.lobby_data_store[(lobby_id, key)] = value
        return True

    def lobby_data(self, lobby_id, key):
        return self.lobby_data_store.get((lobby_id, key), "")

    def set_lobby_joinable(self, lobby_id, joinable):
        self._record("set_lobby_joinable", lobby_id, joinable)
        return True

    def send_message(self, steam_id, data, reliable, channel):
        self.sent.append((steam_id, data, reliable, channel))
        return self.send_result

    def receive_messages(self, channel, limit):
        ready = [item for item in self.inbox if item[2] == channel][:limit]
        for item in ready:
            self.inbox.remove(item)
        return ready

    def accept_session(self, steam_id):
        self.accepted.append(steam_id)
        return True

    def close_session(self, steam_id):
        self.closed.append(steam_id)
        return True

    def complete_create(self, call, result=RESULT_OK, lobby_id=LOBBY_ID, entry_first=False):
        completed = (API_CALL_COMPLETED, (call, LOBBY_CREATED, (result, lobby_id)))
        entry = (LOBBY_ENTER, (lobby_id, ChatRoomEnterResponse.SUCCESS))
        if result != RESULT_OK:
            self.queue.append(completed)
            return
        self.members[lobby_id] = [OWN_ID]
        self.owners[lobby_id] = OWN_ID
        self.queue.extend([entry, completed] if entry_first else [completed, entry])

    def complete_join(self, call, lobby_id=LOBBY_ID, response=ChatRoomEnterResponse.SUCCESS):
        self.queue.append((API_CALL_COMPLETED, (call, LOBBY_ENTER, (lobby_id, response))))
        self.queue.append((LOBBY_ENTER, (lobby_id, response)))
        if response == ChatRoomEnterResponse.SUCCESS:
            self.members[lobby_id] = [FRIEND_ID, OWN_ID]
            self.owners[lobby_id] = FRIEND_ID

    def fail_call(self, call, kind):
        self.queue.append((API_CALL_COMPLETED, (call, kind, None)))

    def member_joins(self, steam_id, lobby_id=LOBBY_ID):
        self.members.setdefault(lobby_id, []).append(steam_id)
        self.queue.append((LOBBY_CHAT_UPDATE, (lobby_id, steam_id, MemberStateChange.ENTERED)))

    def member_leaves(self, steam_id, lobby_id=LOBBY_ID, change=MemberStateChange.LEFT):
        self.members[lobby_id].remove(steam_id)
        self.queue.append((LOBBY_CHAT_UPDATE, (lobby_id, steam_id, change)))

    def invite_accepted(self, lobby_id, friend_id):
        self.queue.append((LOBBY_JOIN_REQUESTED, (lobby_id, friend_id)))

    def session_requested(self, steam_id):
        self.queue.append((SESSION_REQUEST, (steam_id,)))

    def session_failed(self, steam_id, reason, debug):
        self.queue.append((SESSION_FAILED, (steam_id, reason, debug)))

    def last_call(self):
        return self.next_call
