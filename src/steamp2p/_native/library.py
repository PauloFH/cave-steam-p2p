from __future__ import annotations

import ctypes
import os

from ..errors import SteamLibraryError
from .structs import IS_WINDOWS

LIBRARY_NAME = "steam_api64.dll" if IS_WINDOWS else "libsteam_api.so"
LIBRARY_ENV = "STEAMP2P_LIBRARY"


def executable_dir() -> str:
    """Directory of the running executable (the Cave editor or player), or '' if unknown."""
    if IS_WINDOWS:
        buffer = ctypes.create_unicode_buffer(32768)
        length = ctypes.windll.kernel32.GetModuleFileNameW(None, buffer, len(buffer))
        return os.path.dirname(buffer.value) if length else ""
    try:
        return os.path.dirname(os.readlink("/proc/self/exe"))
    except OSError:
        return ""


def process_command_line() -> str:
    """Command line of the running process, where Steam puts ``+connect_lobby`` on invite launches."""
    if IS_WINDOWS:
        get_command_line = ctypes.windll.kernel32.GetCommandLineW
        get_command_line.restype = ctypes.c_wchar_p
        return get_command_line() or ""
    try:
        with open("/proc/self/cmdline", "rb") as handle:
            return handle.read().replace(b"\0", b" ").decode("utf-8", "replace")
    except OSError:
        return ""


def candidate_paths(path: str | None = None) -> list:
    if path:
        return [path]
    candidates = []
    if os.environ.get(LIBRARY_ENV):
        candidates.append(os.environ[LIBRARY_ENV])
    for directory in (executable_dir(), os.getcwd()):
        if directory:
            full = os.path.join(directory, LIBRARY_NAME)
            if full not in candidates:
                candidates.append(full)
    candidates.append(LIBRARY_NAME)
    return candidates


def load_library(path: str | None = None) -> ctypes.CDLL:
    """Load the Steamworks API library.

    Search order: ``path``, the ``STEAMP2P_LIBRARY`` environment variable, the executable's
    directory, the working directory, then the system loader.
    """
    errors = []
    for candidate in candidate_paths(path):
        if os.path.dirname(candidate) and not os.path.isfile(candidate):
            errors.append("%s: not found" % candidate)
            continue
        try:
            return ctypes.CDLL(candidate)
        except OSError as error:
            errors.append("%s: %s" % (candidate, error))
    raise SteamLibraryError("Could not load %s. Tried:\n  %s" % (LIBRARY_NAME, "\n  ".join(errors)))
