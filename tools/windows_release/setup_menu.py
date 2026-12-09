"""Show the install and firmware actions from one downloadable executable."""

from pathlib import Path
import subprocess
import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk
import winreg

from firmware_flasher import FlasherWindow, load_image
from windows_runtime import start_program


INSTALL_RECORD = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{9062216B-37F1-4B06-BE06-09056ABE4F42}_is1"


class SetupMenu:
    def __init__(self, root, resources):
        self.root = root
        self.resources = resources
        self.installer = resources / "InstallSpectrometer.exe"
        self.root.title("VIS-NIR Spectrometer Setup")
        self.root.resizable(False, False)
        panel = ttk.Frame(root, padding=26)
        panel.grid(sticky="nsew")
        ttk.Label(panel, text="VIS-NIR Spectrometer", font=("Segoe UI", 18, "bold")).grid(sticky="w")
        ttk.Label(panel, text="Choose what you want to do.").grid(sticky="w", pady=(4, 18))
        self.install_button = ttk.Button(panel, text="Install Spectrometer", command=self.open_install)
        self.install_button.grid(sticky="ew")
        ttk.Label(panel, text="Install or update the Windows measurement app.").grid(sticky="w", pady=(4, 14))
        self.flash_button = ttk.Button(panel, text="Flash STM32 Firmware", command=self.open_flash)
        self.flash_button.grid(sticky="ew")
        ttk.Label(panel, text="Update the microcontroller through an ST-LINK probe.").grid(sticky="w", pady=(4, 0))
        self.install_button.focus_set()

    def open_install(self):
        try:
            process = start_program(self.installer)
        except OSError as error:
            messagebox.showerror(self.root.title(), f"Could not start the app installer.\n\n{error}", parent=self.root)
            return
        self.root.withdraw()
        self.wait_for_install(process)

    def wait_for_install(self, process):
        status = process.poll()
        if status is None:
            self.root.after(300, self.wait_for_install, process)
            return
        if status == 0:
            self.root.destroy()
            return
        self.root.deiconify()
        if status not in (2, 5):
            messagebox.showerror(self.root.title(), f"The app installer exited with code {status}.", parent=self.root)

    def open_flash(self):
        self.root.withdraw()
        window = tk.Toplevel(self.root)
        FlasherWindow(window, self.resources / "firmware")

        def return_to_menu(event):
            if event.widget == window:
                self.root.deiconify()

        window.bind("<Destroy>", return_to_menu)
        return window


def verify_setup(menu, result):
    """Exercise the setup menu and silently install, launch, and uninstall a test copy."""
    load_image(menu.resources / "firmware")
    menu.root.deiconify()
    menu.root.update()
    if not (menu.install_button.winfo_viewable() and menu.flash_button.winfo_viewable()):
        raise RuntimeError("The setup options are missing from the first screen.")
    firmware_window = menu.open_flash()
    firmware_window.deiconify()
    firmware_window.update()
    if firmware_window.title() != "VIS-NIR Firmware Updater" or not firmware_window.winfo_viewable():
        raise RuntimeError("The firmware option did not open the integrated updater.")
    firmware_window.destroy()
    menu.root.update()
    if not menu.install_button.winfo_viewable():
        raise RuntimeError("Closing the updater did not restore the setup menu.")
    menu.root.withdraw()

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, INSTALL_RECORD, access=winreg.KEY_READ | winreg.KEY_WOW64_64KEY):
            raise RuntimeError("Run the setup check under a Windows account without an existing installation.")
    except FileNotFoundError:
        pass

    target = result.parent / "Test Installation"
    if target.exists():
        raise RuntimeError("The setup check requires an unused test installation directory.")
    quiet = ("/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOICONS")
    try:
        with start_program(menu.installer, *quiet, f"/DIR={target}", f"/LOG={result.parent / 'install.log'}") as setup:
            if setup.wait(timeout=110) != 0:
                raise RuntimeError("The embedded app installation failed.")
        marker = result.parent / "installed-app.txt"
        launcher = target / "VIS-NIR Spectrometer.exe"
        with start_program(launcher, "--smoke-test", marker) as process:
            if process.wait(timeout=165) or not marker.is_file() or marker.read_text(encoding="utf-8") != "OK":
                raise RuntimeError("The installed launcher failed its app and updater startup check.")
    finally:
        uninstaller = target / "unins000.exe"
        if uninstaller.is_file():
            with start_program(uninstaller, *quiet, f"/LOG={result.parent / 'uninstall.log'}") as removal:
                if removal.wait(timeout=110) != 0:
                    raise RuntimeError("The test installation could not be removed.")
    if (target / "VIS-NIR Spectrometer.exe").exists():
        raise RuntimeError("The test launcher was not removed by Uninstall.")
    # Inno's temporary uninstaller can hold its log after the original process exits.
    # Release the test directory only after that last Windows handle closes.
    uninstall_log = result.parent / "uninstall.log"
    deadline = time.monotonic() + 30
    while True:
        try:
            uninstall_log.unlink(missing_ok=True)
            break
        except PermissionError as error:
            if error.winerror != 32 or time.monotonic() >= deadline:
                raise
            time.sleep(0.25)


def main():
    resources = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    root = tk.Tk()
    menu = SetupMenu(root, resources)
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        result = Path(sys.argv[2]).resolve()
        try:
            verify_setup(menu, result)
        except (OSError, RuntimeError, subprocess.TimeoutExpired, tk.TclError) as error:
            result.write_text(str(error), encoding="utf-8")
        else:
            result.write_text("OK", encoding="utf-8")
        finally:
            root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
