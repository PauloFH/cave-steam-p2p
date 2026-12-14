# cave-steam-p2p

[Português](README.pt-BR.md)

Peer-to-peer multiplayer for [Cave Engine](https://unidaystudio.itch.io/cave-engine) games using Steam lobbies, friend invites and Steam's relay network. Players host and join matches without port forwarding and without a dedicated server.

```python
import steamp2p

session = steamp2p.Session()
session.lobby.create(max_members=4)

# every frame
for event in session.update():
    if isinstance(event, steamp2p.MemberJoined):
        session.messages.send(event.steam_id, b"welcome")

for message in session.messages.receive():
    print(message.sender, message.data)
```

## Why

Cave's built-in `cave.steam` module covers achievements and the overlay, and `cave.network` is a raw ENet client/server that connects by IP and port. Neither offers lobbies, friend invites or NAT traversal, which is what a "play with friends" game needs.

`steamp2p` calls the Steamworks flat C API through `ctypes` and exposes:

- **Lobbies**: create, join, leave, lobby data, member list and owner.
- **Invites**: open the Steam overlay invite dialog, join when an invite is accepted, and join when the game is launched from an invite (`+connect_lobby`).
- **Messages**: reliable or unreliable packets on numbered channels through `ISteamNetworkingMessages`, relayed by Steam when a direct connection is not possible.

## Requirements

- Cave Engine for Windows. Developed against 1.6.4, which embeds CPython 3.7.4.
- The Steam client running and logged in.
- `steam_api64.dll` from your own [Steamworks SDK](https://partner.steamgames.com/doc/sdk) download (`redistributable_bin/win64`). Valve's terms do not allow this repository to ship it.
- A Steam App ID. App ID `480` (Spacewar) works for development.
- Python 3.8+ on your machine to run the installer.

## Installation

Cave ships a trimmed Python without `ctypes`. The installer downloads the official Python 3.7.4 embeddable package from python.org, checks its SHA-256 and that your Cave embeds the same Python build, and copies only `_ctypes`, `ctypes` and `struct` together with the `steamp2p` package:

```bash
python tools/install_runtime.py install --cave "C:/cave" \
    --steam-library "C:/sdk/redistributable_bin/win64/steam_api64.dll" \
    --app-id 480
```

`--app-id` writes `steam_appid.txt` next to the editor so Steam knows which game is running during development. Do not ship that file with a release build.

Existing files the installer did not create, such as a `steam_appid.txt` you already have, are never replaced unless you pass `--overwrite`. Every file the installer adds is recorded, so it can be removed cleanly:

```bash
python tools/install_runtime.py uninstall --cave "C:/cave"
```

### Exported games

Cave's **Build Windows Game** copies only the top-level files of `Lib` and leaves out `DLLs`, so the exported game would miss `ctypes` and `steamp2p`. Run `bundle` on the exported folder after every build:

```bash
python tools/install_runtime.py bundle --build "MyProject/Bin/Win64/My Game" --app-id 480
```

`steam_api64.dll` is already copied by the export. `--app-id` is only for running the build outside Steam while testing; ship your game without `steam_appid.txt`.

## Usage in Cave

[`examples/cave/SteamLobby.py`](examples/cave/SteamLobby.py) is a complete component: H hosts a lobby, I opens the invite overlay, Space pings every player. Create a Python script asset with its contents and attach the `SteamLobby` component to an entity.

The pattern for any game:

1. Create one `steamp2p.Session` when the game starts and call `shutdown()` when it ends. Only one session can be active per process.
2. Call `session.update()` once per frame and react to the events it returns.
3. Call `session.messages.receive()` once per frame for each channel you use.

### Players walking together

[`examples/cave/SteamPlayers.py`](examples/cave/SteamPlayers.py) extends the lobby controls with player replication. Each game simulates its own player with Cave's character physics and sends the result, world position, facing and current animation, 20 times per second on an unreliable channel. Other players appear as animated copies of the local player's mesh, smoothed between packets, with a box collider so players bump into each other. The collider stays a ghost until two players have been apart once, so players that spawn on the same spot do not launch each other into the air.

Two Cave API details the example works around: `cave.Quaternion(a, b, c, d)` takes `w` first, so quaternions are built field by field, and the rigid body component is added as `"RigidBodyComponent"`.

### Events

`Session.update()` returns a list of these events:

- `LobbyCreated(lobby_id)` and `LobbyCreateFailed(result)`
- `LobbyEntered(lobby_id)` and `LobbyEnterFailed(lobby_id, response)`
- `MemberJoined(lobby_id, steam_id)` and `MemberLeft(lobby_id, steam_id, state_change)`
- `InviteAccepted(lobby_id, friend_id)`: the session joins automatically unless created with `auto_join_invites=False`
- `PeerSessionFailed(steam_id, end_reason, debug)`

### Messages

- `send(steam_id, data, reliable=True, channel=0)` returns whether Steam accepted the packet.
- `broadcast(data, reliable=True, channel=0)` sends to every other lobby member and returns how many sends were accepted.
- `receive(channel=0, limit=64)` returns `Message(sender, data, channel)` objects.

Payloads are `bytes` of up to 512 KiB. Serialize game state yourself; the `struct` module is available after installation. Use unreliable messages for frequent state such as positions and reliable ones for events that must arrive.

Incoming P2P sessions are accepted only from members of the current lobby, and a member's session is closed when they leave.

## Testing without a second PC

[`examples/headless_peer.py`](examples/headless_peer.py) is a console player that hosts or joins a lobby and replies to every message. Run it on another machine with a different Steam account:

```bash
PYTHONPATH=src python examples/headless_peer.py --join <lobby id> --library ./libsteam_api.so
```

The library itself runs on any CPython 3.7+ on Windows or Linux, which is what makes the headless peer possible.

## Development

```bash
python tests/run.py                                              # host Python
python tools/cave_python.py --stdlib tests/run.py                # inside Cave's Python 3.7.4
python tools/cave_python.py --path src tests/cave_runtime_check.py   # only modules Cave ships
```

`tools/cave_python.py` loads Cave's `python37.dll` outside the editor, so the suite runs on the exact interpreter games use. The runtime check fails if the package starts depending on a standard library module that Cave does not include.

## Status

Verified:

- Lobby creation, lobby data and member list from inside the Cave 1.6.4 editor.
- Join, messages and replies between a Windows PC in Cave and a Linux notebook running the headless peer, on different networks (home broadband and a 5G hotspot) with no VPN between them.
- Windows (pack 8) and Linux (pack 4) callback layouts.
- The Steam overlay invite dialog opened from a Cave component in the editor, and the invited player joining automatically after accepting the invite in Steam.
- A game exported with **Build Windows Game** and completed with `bundle`: lobby, overlay invite, automatic join and messages.
- Two players walking together with `SteamPlayers`: the exported Windows game on a PC and the same build on a Linux laptop through Steam's Proton, each seeing the other animated, facing the right way and colliding.

Not verified yet:

- Starting the game from an invite while it is closed (`+connect_lobby`).
- Using `steamp2p` together with `cave.steam` in the same game.

Not supported yet: games running on the Linux version of Cave. It embeds Python 3.10 statically without exporting the Python C API, so it cannot load `_ctypes` or any other extension module. Linux players can run the Windows build through Proton, which is how the test above ran.

Known behaviour: the Linux Steam client sometimes prints `steamnetworkingsockets_internal.h (769) : !IsLocked()` once a P2P session starts. It comes from inside Steam, also appears with a minimal script that does not use this library, and messages keep flowing.

## License

MIT. Steamworks is a trademark of Valve Corporation; this project is not affiliated with Valve or Uniday Studio.
