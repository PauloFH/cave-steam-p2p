import cave
import cave.event

import steamp2p


class SteamLobby(cave.Component):
    """Minimal lobby controls: H hosts, I opens the invite overlay, Space pings every peer."""

    maxMembers = 4

    def start(self, scene: cave.Scene):
        self.session = None
        try:
            self.session = steamp2p.Session()
        except steamp2p.SteamP2PError as error:
            print("[steamp2p]", error)
            return
        print("[steamp2p] connected as", self.session.persona_name)

    def update(self):
        session = self.session
        if session is None:
            return

        for event in session.update():
            print("[steamp2p]", event)

        events = cave.getEvents()
        if events.pressed(cave.event.KEY_H):
            session.lobby.create(max_members=self.maxMembers)
        if events.pressed(cave.event.KEY_I) and session.lobby.in_lobby:
            session.lobby.invite_friends()
        if events.pressed(cave.event.KEY_SPACE) and session.lobby.in_lobby:
            sent = session.messages.broadcast(b"ping")
            print("[steamp2p] ping sent to", sent, "peer(s)")

        for message in session.messages.receive():
            print("[steamp2p]", session.lobby.member_name(message.sender), "says", message.data)

    def end(self, scene: cave.Scene):
        if self.session is not None:
            self.session.shutdown()
            self.session = None
