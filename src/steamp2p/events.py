from __future__ import annotations


class Event:
    """Base class for events returned by :meth:`steamp2p.Session.update`."""

    __slots__ = ()

    def __init__(self, *values) -> None:
        if len(values) != len(self.__slots__):
            raise TypeError(
                "%s expects %d values, got %d" % (type(self).__name__, len(self.__slots__), len(values))
            )
        for name, value in zip(self.__slots__, values):
            setattr(self, name, value)

    def __eq__(self, other: object) -> bool:
        return type(self) is type(other) and all(
            getattr(self, name) == getattr(other, name) for name in self.__slots__
        )

    def __ne__(self, other: object) -> bool:
        return not self == other

    def __hash__(self) -> int:
        return hash((type(self),) + tuple(getattr(self, name) for name in self.__slots__))

    def __repr__(self) -> str:
        fields = ", ".join("%s=%r" % (name, getattr(self, name)) for name in self.__slots__)
        return "%s(%s)" % (type(self).__name__, fields)


class LobbyCreated(Event):
    """The lobby requested with :meth:`Lobby.create` exists and the local player owns it."""

    __slots__ = ("lobby_id",)


class LobbyCreateFailed(Event):
    """Steam could not create the lobby. ``result`` is the ``EResult`` code, or None on I/O failure."""

    __slots__ = ("result",)


class LobbyEntered(Event):
    """The local player is now inside ``lobby_id``."""

    __slots__ = ("lobby_id",)


class LobbyEnterFailed(Event):
    """Joining ``lobby_id`` failed. ``response`` is a :class:`ChatRoomEnterResponse` value."""

    __slots__ = ("lobby_id", "response")


class MemberJoined(Event):
    __slots__ = ("lobby_id", "steam_id")


class MemberLeft(Event):
    """``state_change`` is a combination of :class:`MemberStateChange` flags."""

    __slots__ = ("lobby_id", "steam_id", "state_change")


class InviteAccepted(Event):
    """The local player accepted an invite to ``lobby_id`` from ``friend_id`` in the Steam overlay."""

    __slots__ = ("lobby_id", "friend_id")


class PeerSessionFailed(Event):
    """The P2P session with ``steam_id`` closed with ``end_reason`` (``ESteamNetConnectionEnd``)."""

    __slots__ = ("steam_id", "end_reason", "debug")


class Message:
    """A packet received from another player."""

    __slots__ = ("sender", "data", "channel")

    def __init__(self, sender: int, data: bytes, channel: int) -> None:
        self.sender = sender
        self.data = data
        self.channel = channel

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Message) and (self.sender, self.data, self.channel) == (
            other.sender,
            other.data,
            other.channel,
        )

    def __ne__(self, other: object) -> bool:
        return not self == other

    def __hash__(self) -> int:
        return hash((self.sender, self.data, self.channel))

    def __repr__(self) -> str:
        return "Message(sender=%r, data=%r, channel=%r)" % (self.sender, self.data, self.channel)
