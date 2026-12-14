from __future__ import annotations

from .constants import MAX_MESSAGE_SIZE, RESULT_OK
from .events import Message

DEFAULT_RECEIVE_LIMIT = 64


class Messages:
    """Peer-to-peer messages between lobby members, relayed by Steam when needed.

    Obtained through :attr:`Session.messages`.
    """

    def __init__(self, api, lobby, own_id: int) -> None:
        self._api = api
        self._lobby = lobby
        self._own_id = own_id

    def send(self, steam_id: int, data: bytes, reliable: bool = True, channel: int = 0) -> bool:
        """Queue ``data`` for ``steam_id``. Returns True when Steam accepted the message."""
        if steam_id == self._own_id:
            raise ValueError("Cannot send a message to yourself")
        payload = _payload(data)
        return self._api.send_message(steam_id, payload, reliable, channel) == RESULT_OK

    def broadcast(self, data: bytes, reliable: bool = True, channel: int = 0) -> int:
        """Send ``data`` to every other lobby member. Returns how many sends Steam accepted."""
        payload = _payload(data)
        return sum(
            1
            for peer in self._lobby.peers()
            if self._api.send_message(peer, payload, reliable, channel) == RESULT_OK
        )

    def receive(self, channel: int = 0, limit: int = DEFAULT_RECEIVE_LIMIT) -> list:
        """Return the :class:`Message` objects that arrived on ``channel`` since the last call."""
        if limit < 1:
            raise ValueError("limit must be positive")
        return [Message(sender, data, ch) for sender, data, ch in self._api.receive_messages(channel, limit)]


def _payload(data) -> bytes:
    payload = bytes(data)
    if not payload:
        raise ValueError("Message is empty")
    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Message exceeds %d bytes" % MAX_MESSAGE_SIZE)
    return payload
