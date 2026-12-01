"""Paths and process startup for the frozen Windows release tools."""

import ctypes
import os
from pathlib import Path
import subprocess
import sys


def executable_directory():
    entrypoint = sys.executable if getattr(sys, "frozen", False) else sys.argv[0]
    return Path(entrypoint).resolve().parent


def start_program(executable, *arguments, **options):
    # PyInstaller puts its own DLLs first. Each packaged app and ST's CLI must
    # start with its own DLL search path, even when launched from a one-file EXE.
    frozen_windows = os.name == "nt" and getattr(sys, "frozen", False)
    env = os.environ.copy()
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if frozen_windows:
        ctypes.windll.kernel32.SetDllDirectoryW(None)
    try:
        return subprocess.Popen(
            [str(executable), *map(str, arguments)], cwd=executable.parent, env=env, **options
        )
    finally:
        if frozen_windows:
            ctypes.windll.kernel32.SetDllDirectoryW(str(sys._MEIPASS))
