import struct

import cave
import cave.event

import steamp2p

# kind, position xyz, mesh rotation quaternion xyzw, animation index
STATE_FORMAT = "<B3f4fB"
STATE_KIND = 1
STATE_CHANNEL = 1
ANIMATIONS = ("p-idle", "p-walk", "p-run", "p-fall")


def quaternion(x: float, y: float, z: float, w: float) -> cave.Quaternion:
    # cave.Quaternion(a, b, c, d) takes w first, so set the fields by name
    rotation = cave.Quaternion()
    rotation.x, rotation.y, rotation.z, rotation.w = x, y, z, w
    return rotation


class RemotePlayer:
    def __init__(self, scene: cave.Scene, template_mesh: cave.Entity):
        self.root = scene.newEntity()
        self.root.name = "Remote Player"
        self.root.add("Transform")
        self.mesh = scene.copyEntity(template_mesh)
        self.mesh.setParent(self.root)
        self.mesh.getTransform().setPosition(template_mesh.getTransform().getPosition())
        self.transform = self.root.getTransform()
        self.mesh_transform = self.mesh.getTransform()
        self.animator = self.mesh.get("Animation")
        self.target_position = None
        self.target_rotation = None
        self.animation = -1

    def apply(self, position: cave.Vector3, rotation: cave.Quaternion, animation: int):
        if self.target_position is None or (position - self.transform.getWorldPosition()).length() > 5:
            self.transform.setWorldPosition(position)
        self.target_position = position
        self.target_rotation = rotation
        if animation != self.animation and 0 <= animation < len(ANIMATIONS):
            self.animation = animation
            if self.animator is not None:
                self.animator.playByName(ANIMATIONS[animation], blend=0.2, loop=True)

    def follow(self, dt: float):
        if self.target_position is None:
            return
        weight = min(1.0, 12.0 * dt)
        current = self.transform.getWorldPosition()
        self.transform.setWorldPosition(current + (self.target_position - current) * weight)
        self.mesh_transform.sLerpQuaternion(self.target_rotation, weight)

    def destroy(self):
        self.root.kill()


class SteamPlayers(cave.Component):
    """Lobby controls plus player replication: H hosts, I invites, P pings.

    Every player sends its position, facing and animation 20 times per second on an
    unreliable channel, and sees the other players as animated copies of its own mesh.
    """

    playerName = "Player"
    maxMembers = 4
    sendRate = 20.0

    def start(self, scene: cave.Scene):
        self.scene = scene
        self.remotes = {}
        self.send_timer = 0.0
        self.session = None
        self.player = scene.get(self.playerName)
        if self.player is None:
            print("[steamp2p] no entity named", self.playerName)
            return
        self.player_transform = self.player.getTransform()
        self.character = self.player.get("Character")
        self.player_mesh = self.player.getChild("Mesh")
        self.mesh_transform = self.player_mesh.getTransform()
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
            if isinstance(event, (steamp2p.MemberLeft, steamp2p.PeerSessionFailed)):
                self.remove_remote(event.steam_id)

        events = cave.getEvents()
        if events.pressed(cave.event.KEY_H):
            self.clear_remotes()
            session.lobby.create(max_members=self.maxMembers)
        if events.pressed(cave.event.KEY_I) and session.lobby.in_lobby:
            session.lobby.invite_friends()
        if events.pressed(cave.event.KEY_P) and session.lobby.in_lobby:
            print("[steamp2p] ping sent to", session.messages.broadcast(b"ping"), "peer(s)")

        if not session.lobby.in_lobby:
            self.clear_remotes()
            return

        dt = cave.getDeltaTime()
        self.send_timer += dt
        if self.send_timer >= 1.0 / self.sendRate:
            self.send_timer = 0.0
            session.messages.broadcast(self.local_state(), reliable=False, channel=STATE_CHANNEL)

        for message in session.messages.receive(channel=STATE_CHANNEL):
            self.receive_state(message)
        for message in session.messages.receive():
            print("[steamp2p]", session.lobby.member_name(message.sender), "says", message.data)

        for remote in self.remotes.values():
            remote.follow(dt)

    def local_state(self) -> bytes:
        position = self.player_transform.getWorldPosition()
        rotation = self.mesh_transform.getQuaternion()
        return struct.pack(
            STATE_FORMAT,
            STATE_KIND,
            position.x, position.y, position.z,
            rotation.x, rotation.y, rotation.z, rotation.w,
            self.local_animation(),
        )

    def local_animation(self) -> int:
        if not self.character.onGround():
            return 3
        speed = self.character.getWalkDirection(True).length()
        if speed < 0.001:
            return 0
        return 2 if speed > 0.05 else 1

    def receive_state(self, message: steamp2p.Message):
        if len(message.data) != struct.calcsize(STATE_FORMAT):
            return
        kind, x, y, z, qx, qy, qz, qw, animation = struct.unpack(STATE_FORMAT, message.data)
        if kind != STATE_KIND:
            return
        remote = self.remotes.get(message.sender)
        if remote is None:
            remote = RemotePlayer(self.scene, self.player_mesh)
            self.remotes[message.sender] = remote
            print("[steamp2p]", self.session.lobby.member_name(message.sender), "is in the world")
        remote.apply(cave.Vector3(x, y, z), quaternion(qx, qy, qz, qw), animation)

    def remove_remote(self, steam_id: int):
        remote = self.remotes.pop(steam_id, None)
        if remote is not None:
            remote.destroy()

    def clear_remotes(self):
        for steam_id in list(self.remotes):
            self.remove_remote(steam_id)

    def end(self, scene: cave.Scene):
        self.clear_remotes()
        if self.session is not None:
            self.session.shutdown()
            self.session = None
