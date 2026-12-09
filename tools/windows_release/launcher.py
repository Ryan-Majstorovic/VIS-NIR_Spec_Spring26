"""Open the spectrometer directly from its portable or installed shortcut."""

import ctypes
from pathlib import Path
import sys

from windows_runtime import executable_directory, start_program


def main():
    app = executable_directory() / "app" / "VISNIRSpectrometer.exe"
    args = sys.argv[1:]
    smoke_test = len(args) == 2 and args[0] == "--smoke-test"
    if smoke_test:
        args[1] = str(Path(args[1]).resolve())
    try:
        with start_program(app, *args) as process:
            status = process.wait()
        if not status or smoke_test:
            return status
        message = f"The spectrometer exited with code {status}. See Quick Start.txt for the log location."
    except OSError as error:
        message = f"Could not start the spectrometer. Reinstall the app or extract the complete portable ZIP.\n\n{error}"
        if smoke_test:
            Path(args[1]).write_text(message, encoding="utf-8")
            return 1
    ctypes.windll.user32.MessageBoxW(None, message, "VIS-NIR Spectrometer", 0x10)
    return 1


if __name__ == "__main__":
    sys.exit(main())
