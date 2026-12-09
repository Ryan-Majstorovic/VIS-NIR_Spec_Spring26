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
    hide_console_window()
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        from dataclasses import replace
        from tempfile import TemporaryDirectory

        import h5py
        from kivy.clock import Clock
        from frontend.kivy_app import DesktopSpectrometerApp
        from frontend.qe_release_check import exercise_component_import

        for name in ("default_user.json", "default_calibration.json"):
            if not (paths.bundle_root / "configs" / name).is_file():
                raise FileNotFoundError(name)
        result = Path(sys.argv[2])
        with TemporaryDirectory(dir=result.parent) as temporary:
            root = Path(temporary)
            paths = replace(paths, project_root=root, log_dir=root, log_file=root / "startup.log")
            runtime = build_runtime(paths, configure_logging(paths.log_file))
            capture = Path(temporary) / "test.h5"
            with h5py.File(capture, "w") as output:
                output["samples"] = [42]
            with h5py.File(capture, "r") as recorded:
                if recorded["samples"][0] != 42:
                    raise RuntimeError("HDF5 readback failed")
            app = DesktopSpectrometerApp(runtime)
            startup_error = None

            def check_after_startup(_elapsed):
                nonlocal startup_error
                try:
                    exercise_component_import(app, result.parent)
                except Exception as error:
                    startup_error = error
                finally:
                    app.stop()

            app.bind(on_start=lambda *_: Clock.schedule_once(check_after_startup, 0.5))
            try:
                app.run()
                if startup_error is not None:
                    raise startup_error
                if not (result.parent / "qe-import-result.json").is_file():
                    raise RuntimeError("The application exited before completing the QE import check")
            finally:
                import logging
                logging.shutdown()
        result.write_text("OK", encoding="utf-8")
        return
    runtime = build_runtime(paths, configure_logging(paths.log_file))
    run_desktop_app(runtime)


if __name__ == "__main__":
    freeze_support()
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        try:
            main()
        except Exception:
            import traceback
            Path(sys.argv[2]).write_text(traceback.format_exc(), encoding="utf-8")
            sys.exit(1)
    else:
        main()
