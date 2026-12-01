from __future__ import annotations

import ctypes
import os
import sys
from multiprocessing import freeze_support
from pathlib import Path

# Embedded Python distributions can omit the script directory from sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

KIVY_NO_ARGS_ENV = "KIVY_NO_ARGS"
KIVY_NO_CONSOLELOG_ENV = "KIVY_NO_CONSOLELOG"
KIVY_MAXFPS_ENV = "KCFG_GRAPHICS_MAXFPS"
DEFAULT_UI_MAX_FPS = "125"


def hide_console_window() -> None:
    """Purpose: hide the extra Windows console. Rationale: keep the desktop app focused on the GUI."""
    if os.name != "nt":
        return

    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        console_window = kernel32.GetConsoleWindow()
        if console_window:
            user32.ShowWindow(console_window, 0)
    except Exception:
        pass


def main() -> None:
    """Purpose: build the runtime and launch the desktop UI. Rationale: keep startup wiring in one clear entrypoint."""
    os.environ.setdefault(KIVY_NO_ARGS_ENV, "1")
    os.environ.setdefault(KIVY_NO_CONSOLELOG_ENV, "1")
    os.environ.setdefault(KIVY_MAXFPS_ENV, DEFAULT_UI_MAX_FPS)

    from kivy.config import Config

    Config.set("graphics", "maxfps", DEFAULT_UI_MAX_FPS)

    from backend.core.runtime import build_runtime, configure_logging, resolve_runtime_paths
    from frontend.kivy_app import run_desktop_app

    paths = resolve_runtime_paths(Path(__file__).resolve().parent)
    logger = configure_logging(paths.log_file)
    runtime = build_runtime(paths, logger)
    hide_console_window()
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        from tempfile import TemporaryDirectory

        import h5py
        from kivy.clock import Clock
        from frontend.kivy_app import DesktopSpectrometerApp

        for name in ("default_user.json", "default_calibration.json"):
            if not (paths.bundle_root / "configs" / name).is_file():
                raise FileNotFoundError(name)
        result = Path(sys.argv[2])
        with TemporaryDirectory(dir=result.parent) as temporary:
            capture = Path(temporary) / "test.h5"
            with h5py.File(capture, "w") as output:
                output["samples"] = [42]
            with h5py.File(capture, "r") as recorded:
                if recorded["samples"][0] != 42:
                    raise RuntimeError("HDF5 readback failed")
        app = DesktopSpectrometerApp(runtime)
        stopped = False

        def stop_after_startup(_elapsed):
            nonlocal stopped
            app.stop()
            stopped = True

        Clock.schedule_once(stop_after_startup, 0.5)
        app.run()
        if not stopped:
            raise RuntimeError("The application event loop exited during startup")
        result.write_text("OK", encoding="utf-8")
        return
    run_desktop_app(runtime)


if __name__ == "__main__":
    freeze_support()
    main()
