"""Run a Python script inside Cave Engine's embedded interpreter, outside the editor.

The script sees the same ``sys.path`` as code running in Cave, preceded by any ``--path`` entries.
Useful to check that code only relies on modules Cave actually ships.

Usage:
    python tools/cave_python.py --cave "C:/cave" [--path DIR ...] script.py [args...]
"""

from __future__ import annotations

import argparse
import ctypes
import os
import sys
import tempfile
import zipfile
from pathlib import Path

BOOTSTRAP = """
import sys
sys.path[:] = {paths!r}
sys.argv[:] = {argv!r}
_output = open({output!r}, "w", encoding="utf-8", errors="replace")
sys.stdout = sys.stderr = _output
_exit_code = 0
try:
    _globals = {{"__name__": "__main__", "__file__": {script!r}}}
    with open({script!r}, encoding="utf-8") as _source:
        exec(compile(_source.read(), {script!r}, "exec"), _globals)
except SystemExit as _exit:
    _exit_code = _exit.code if isinstance(_exit.code, int) else (0 if _exit.code is None else 1)
except BaseException as _error:
    _exit_code = 1
    _trace = _error.__traceback__
    print("Traceback (most recent call last):")
    while _trace is not None:
        print('  File "%s", line %d' % (_trace.tb_frame.f_code.co_filename, _trace.tb_lineno))
        _trace = _trace.tb_next
    print("%s: %s" % (type(_error).__name__, _error))
finally:
    _output.close()
    with open({status!r}, "w") as _status:
        _status.write(str(_exit_code))
"""


def run(cave: Path, script: Path, extra_paths: list, script_args: list) -> int:
    if not sys.platform.startswith("win"):
        raise SystemExit("Cave's embedded interpreter is only available on Windows")
    home = cave.as_posix()
    paths = [Path(path).resolve().as_posix() for path in extra_paths]
    paths += [home + "/python37.zip", home + "/DLLs", home + "/lib", home]
    with tempfile.TemporaryDirectory() as workdir:
        output = os.path.join(workdir, "output.txt")
        status = os.path.join(workdir, "status.txt")
        os.add_dll_directory(str(cave))
        python = ctypes.PyDLL(str(cave / "python37.dll"))
        python.Py_SetPythonHome.argtypes = [ctypes.c_wchar_p]
        python.Py_SetPythonHome(home)
        python.Py_InitializeEx(0)
        code = BOOTSTRAP.format(
            paths=paths,
            argv=[script.as_posix()] + script_args,
            output=output,
            status=status,
            script=script.as_posix(),
        )
        python.PyRun_SimpleString(code.encode("utf-8"))
        if os.path.isfile(output):
            with open(output, encoding="utf-8") as handle:
                sys.stdout.write(handle.read())
        if not os.path.isfile(status):
            return 1
        with open(status) as handle:
            return int(handle.read())


def full_stdlib() -> Path:
    """Path to the complete Python 3.7.4 standard library zip, extracted from the embeddable package."""
    from install_runtime import CACHE_DIR, fetch_embed_package

    stdlib = CACHE_DIR / "python37.zip"
    if not stdlib.is_file():
        with zipfile.ZipFile(fetch_embed_package()) as embed:
            stdlib.write_bytes(embed.read("python37.zip"))
    return stdlib


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cave", default="C:/cave", help="Cave Engine installation folder")
    parser.add_argument("--path", action="append", default=[], help="extra sys.path entry (repeatable)")
    parser.add_argument(
        "--stdlib",
        action="store_true",
        help="also expose the full Python 3.7.4 standard library (needed by unittest)",
    )
    parser.add_argument("script", help="script to run")
    parser.add_argument("args", nargs=argparse.REMAINDER, help="arguments passed to the script")
    args = parser.parse_args()
    extra_paths = list(args.path)
    if args.stdlib:
        extra_paths.append(str(full_stdlib()))
    return run(Path(args.cave).resolve(), Path(args.script).resolve(), extra_paths, args.args)


if __name__ == "__main__":
    sys.exit(main())
