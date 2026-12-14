from __future__ import annotations


class LobbyType:
    PRIVATE = 0
    FRIENDS_ONLY = 1
    PUBLIC = 2
    INVISIBLE = 3


class MemberStateChange:
    ENTERED = 0x01
    LEFT = 0x02
    DISCONNECTED = 0x04
    KICKED = 0x08
    BANNED = 0x10


class ChatRoomEnterResponse:
    SUCCESS = 1
    DOES_NOT_EXIST = 2
    NOT_ALLOWED = 3
    FULL = 4
    ERROR = 5
    BANNED = 6
    LIMITED = 7
    CLAN_DISABLED = 8
    COMMUNITY_BAN = 9
    MEMBER_BLOCKED_YOU = 10
    YOU_BLOCKED_MEMBER = 11
    RATE_LIMIT_EXCEEDED = 15


RESULT_OK = 1
MAX_MESSAGE_SIZE = 512 * 1024
