"""The entry point at the root of the extracted Windows release."""

from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from windows_runtime import executable_directory, start_program


APP_EXE = Path("app/VISNIRSpectrometer.exe")
FLASHER_EXE = Path("firmware/FirmwareFlasher.exe")


def main():
    directory = executable_directory()
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        result = Path(sys.argv[2]).resolve()
        try:
            root = tk.Tk()
            root.withdraw()
            root.destroy()
            for relative in (APP_EXE, FLASHER_EXE):
                marker = result.with_name(relative.stem + ".txt")
                with start_program(directory / relative, "--smoke-test", marker) as process:
                    try:
                        code = process.wait(timeout=75)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        raise RuntimeError(f"{relative.name} did not exit during the launch check.") from None
                if code or not marker.is_file() or marker.read_text(encoding="utf-8") != "OK":
                    raise RuntimeError(f"{relative.name} failed the launch check (exit code {code}).")
        except (OSError, RuntimeError, tk.TclError) as error:
            result.write_text(str(error), encoding="utf-8")
            return
        result.write_text("OK", encoding="utf-8")
        return

    root = tk.Tk()
    root.title("VIS-NIR Spectrometer")
    root.resizable(False, False)
    panel = ttk.Frame(root, padding=24)
    panel.grid(sticky="nsew")

    def wait_for_exit(process):
        exit_code = process.poll()
        if exit_code is None:
            root.after(300, wait_for_exit, process)
            return
        root.deiconify()
        if exit_code:
            messagebox.showerror(
                root.title(), f"The program exited with code {exit_code}. See Quick Start.txt for log locations.",
                parent=root,
            )

    def open_program(relative):
        try:
            process = start_program(directory / relative)
        except OSError as error:
            messagebox.showerror(
                root.title(), f"Could not open {relative.name}. Extract the complete release ZIP and try again.\n\n{error}",
                parent=root,
            )
            return
        root.withdraw()
        wait_for_exit(process)

    ttk.Button(panel, text="Open Spectrometer", command=lambda: open_program(APP_EXE)).grid(sticky="ew")
    ttk.Button(panel, text="Update STM32 Firmware", command=lambda: open_program(FLASHER_EXE)).grid(
        sticky="ew", pady=(10, 0)
    )
    root.mainloop()


if __name__ == "__main__":
    main()
