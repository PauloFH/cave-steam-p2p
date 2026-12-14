"""Install steamp2p and the Python modules it needs into a Cave Engine installation or exported game.

Cave ships a trimmed CPython 3.7.4 without ``ctypes``. This tool downloads the official
Python 3.7.4 embeddable package, verifies it, and copies only what steamp2p needs.

Cave's "Build Windows Game" copies only the top-level files of ``Lib`` and skips ``DLLs``,
so run ``bundle`` on every exported build.

Usage:
    python tools/install_runtime.py install --cave "C:/cave" [--steam-library PATH] [--app-id 480]
    python tools/install_runtime.py bundle --build "Bin/Win64/My Game" [--app-id 480]
    python tools/install_runtime.py uninstall --cave "C:/cave"
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

EMBED_URL = "https://www.python.org/ftp/python/3.7.4/python-3.7.4-embed-amd64.zip"
EMBED_SHA256 = "fb65e5cd595ad01049f73b47bc0ee23fd03f0cbadc56cb318990cee83b37761b"
PYTHON_DLL_SHA256 = "8eb835d88e72e998b82916fb20a252af615d6e641827e013411239d115d5dd69"

REPO_ROOT = Path(__file__).resolve().parent.parent
PACKAGE_DIR = REPO_ROOT / "src" / "steamp2p"
CACHE_DIR = REPO_ROOT / ".cache"
MANIFEST_NAME = "steamp2p.install.json"

STDLIB_MODULES = ("ctypes/", "struct.pyc")
EXCLUDED_STDLIB = ("ctypes/test/",)


class InstallError(Exception):
    pass


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_embed_package() -> Path:
    archive = CACHE_DIR / EMBED_URL.rsplit("/", 1)[1]
    if not archive.is_file() or sha256(archive) != EMBED_SHA256:
        CACHE_DIR.mkdir(exist_ok=True)
        print("Downloading %s" % EMBED_URL)
        with urllib.request.urlopen(EMBED_URL) as response, archive.open("wb") as target:
            shutil.copyfileobj(response, target)
        if sha256(archive) != EMBED_SHA256:
            archive.unlink()
            raise InstallError("Downloaded package does not match the pinned SHA-256")
    return archive


def check_cave(cave: Path, force: bool) -> None:
    python_dll = cave / "python37.dll"
    if not python_dll.is_file():
        raise InstallError("%s is not a Cave Engine folder or exported game (python37.dll missing)" % cave)
    if sha256(python_dll) != PYTHON_DLL_SHA256 and not force:
        raise InstallError(
            "This Cave build embeds a different Python than 3.7.4 x64. Re-run with --force to install anyway."
        )


class Installer:
    def __init__(self, cave: Path, overwrite: bool) -> None:
        self.cave = cave
        self.lib = cave / "Lib"
        self.manifest_path = self.lib / MANIFEST_NAME
        self.owned = set(load_manifest(self.manifest_path))
        self.overwrite = overwrite
        self.written = []

    def write_bytes(self, target: Path, data: bytes) -> None:
        relative = target.relative_to(self.cave).as_posix()
        if target.is_file():
            if target.read_bytes() == data:
                return
            if relative not in self.owned and not self.overwrite:
                raise InstallError("%s already exists with different contents; use --overwrite to replace it" % target)
            target.write_bytes(data)
            return
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        self.written.append(relative)

    def copy_file(self, source: Path, target: Path) -> None:
        self.write_bytes(target, source.read_bytes())

    def install_stdlib(self, archive: Path) -> None:
        with zipfile.ZipFile(archive) as embed:
            self.write_bytes(self.cave / "DLLs" / "_ctypes.pyd", embed.read("_ctypes.pyd"))
            with zipfile.ZipFile(embed.open("python37.zip")) as stdlib:
                for name in stdlib.namelist():
                    wanted = name.startswith(STDLIB_MODULES) and not name.startswith(EXCLUDED_STDLIB)
                    if wanted and not name.endswith("/"):
                        self.write_bytes(self.lib.joinpath(*name.split("/")), stdlib.read(name))

    def install_package(self) -> None:
        target_root = self.lib / "steamp2p"
        for source in sorted(PACKAGE_DIR.rglob("*.py")):
            self.copy_file(source, target_root / source.relative_to(PACKAGE_DIR))

    def save_manifest(self) -> None:
        files = sorted(self.owned | set(self.written))
        if files:
            self.lib.mkdir(parents=True, exist_ok=True)
            self.manifest_path.write_text(json.dumps({"files": files}, indent=2), encoding="utf-8")


def load_manifest(path: Path) -> list:
    if not path.is_file():
        return []
    return json.loads(path.read_text(encoding="utf-8"))["files"]


def install(args: argparse.Namespace) -> None:
    cave = Path(args.cave).resolve()
    check_cave(cave, args.force)
    library = Path(args.steam_library) if args.steam_library else None
    if library is not None and not library.is_file():
        raise InstallError("Steam library not found: %s" % library)
    if args.app_id is not None and args.app_id <= 0:
        raise InstallError("App ID must be a positive number")
    archive = fetch_embed_package()

    installer = Installer(cave, args.overwrite)
    try:
        installer.install_stdlib(archive)
        installer.install_package()
        if library is not None:
            installer.copy_file(library, cave / library.name)
        if args.app_id is not None:
            installer.write_bytes(cave / "steam_appid.txt", str(args.app_id).encode("ascii"))
    finally:
        installer.save_manifest()
    print("Installed steamp2p into %s (%d new files)" % (cave, len(installer.written)))


def bundle(args: argparse.Namespace) -> None:
    build = Path(args.build).resolve()
    check_cave(build, args.force)
    if args.app_id is not None and args.app_id <= 0:
        raise InstallError("App ID must be a positive number")
    archive = fetch_embed_package()

    installer = Installer(build, overwrite=True)
    installer.install_stdlib(archive)
    installer.install_package()
    if args.app_id is not None:
        installer.write_bytes(build / "steam_appid.txt", str(args.app_id).encode("ascii"))
        print("steam_appid.txt is for local testing only; remove it before shipping")
    (build / "Lib" / MANIFEST_NAME).unlink(missing_ok=True)
    if not (build / "steam_api64.dll").is_file():
        print("warning: %s has no steam_api64.dll next to the executable" % build)
    print("Bundled steamp2p into %s (%d new files)" % (build, len(installer.written)))


def uninstall(args: argparse.Namespace) -> None:
    cave = Path(args.cave).resolve()
    manifest_path = cave / "Lib" / MANIFEST_NAME
    files = load_manifest(manifest_path)
    if not files:
        raise InstallError("No steamp2p installation found in %s" % cave)
    targets = [inside(cave, relative) for relative in files]
    for target in targets:
        target.unlink(missing_ok=True)
    manifest_path.unlink()
    for directory in sorted({target.parent for target in targets}, key=lambda path: len(path.parts), reverse=True):
        cache = directory / "__pycache__"
        if cache.is_dir():
            shutil.rmtree(cache)
        if directory != cave and directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    print("Removed %d files from %s" % (len(files), cave))


def inside(root: Path, relative: str) -> Path:
    target = (root / relative).resolve()
    if root != target and root not in target.parents:
        raise InstallError("Manifest entry points outside %s: %s" % (root, relative))
    return target


def parse_args(argv: list) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)

    install_parser = commands.add_parser("install", help="install steamp2p into a Cave folder")
    install_parser.add_argument("--cave", required=True, help="Cave Engine installation folder")
    install_parser.add_argument("--steam-library", help="steam_api64.dll from your Steamworks SDK")
    install_parser.add_argument("--app-id", type=int, help="write steam_appid.txt for development")
    install_parser.add_argument("--force", action="store_true", help="skip the embedded Python check")
    install_parser.add_argument(
        "--overwrite", action="store_true", help="replace existing files that this tool did not install"
    )
    install_parser.set_defaults(handler=install)

    bundle_parser = commands.add_parser("bundle", help="add steamp2p to a game exported by Cave")
    bundle_parser.add_argument("--build", required=True, help="exported game folder with the .exe")
    bundle_parser.add_argument("--app-id", type=int, help="write steam_appid.txt for local testing")
    bundle_parser.add_argument("--force", action="store_true", help="skip the embedded Python check")
    bundle_parser.set_defaults(handler=bundle)

    uninstall_parser = commands.add_parser("uninstall", help="remove files installed by this tool")
    uninstall_parser.add_argument("--cave", required=True, help="Cave Engine installation folder")
    uninstall_parser.set_defaults(handler=uninstall)
    return parser.parse_args(argv)


def main(argv: list | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        args.handler(args)
    except InstallError as error:
        print("error: %s" % error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
