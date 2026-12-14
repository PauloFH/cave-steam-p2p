# Changelog

## 0.1.0

First release.

- `Session` with lobby creation, joining, leaving, lobby data and member events.
- Friend invites through the Steam overlay, automatic join on accepted invites and on `+connect_lobby` launches.
- Reliable and unreliable P2P messages on channels through `ISteamNetworkingMessages`.
- Incoming sessions accepted only from lobby members.
- `tools/install_runtime.py` to add `ctypes` and the package to a Cave Engine installation, with uninstall.
- `tools/cave_python.py` to run scripts and the test suite on Cave's embedded interpreter.
- Cave component and headless console peer examples.
