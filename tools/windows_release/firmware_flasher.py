"""Update the 512 KiB STM32F411 over a selected ST-LINK probe."""

from datetime import datetime, timezone
import hashlib
import json
import msvcrt
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser

from windows_runtime import executable_directory, start_program


IMAGE_NAME = "STM32F411_Basic.bin"
FLASH_BASE = "0x08000000"
FLASH_SIZE = 512 * 1024
PROGRAMMER_NAME = "STM32_Programmer_CLI.exe"
PROGRAMMER_URL = "https://www.st.com/en/development-tools/stm32cubeprog.html"
PROBE_ID = re.compile(r"[A-Za-z0-9]{6,64}", re.ASCII)


def find_programmer():
    for variable in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        location = os.environ.get(variable)
        if location:
            candidate = Path(location) / "STMicroelectronics/STM32Cube/STM32CubeProgrammer/bin" / PROGRAMMER_NAME
            if candidate.is_file():
                return candidate
    if executable := shutil.which(PROGRAMMER_NAME):
        return Path(executable).resolve()
    return next(iter(sorted(Path("C:/ST").glob(
        "STM32CubeIDE_*/STM32CubeIDE/plugins/*cubeprogrammer.*/tools/bin/" + PROGRAMMER_NAME
    ), reverse=True)), None)


def load_image(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    image = (directory / IMAGE_NAME).read_bytes()
    checksum = hashlib.sha256(image).hexdigest()
    if not isinstance(manifest, dict) or manifest.get("firmware") != "production" or manifest.get("bin_sha256") != checksum:
        raise RuntimeError("The production firmware checksum does not match. Extract a fresh copy of the release ZIP.")
    if not 8 <= len(image) <= FLASH_SIZE:
        raise RuntimeError("The firmware file has an invalid size for the STM32F411.")
    return image


def run_programmer(cli, *arguments, report):
    with start_program(
        cli, *arguments, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, errors="replace", creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    ) as process:
        try:
            output, _ = process.communicate(timeout=120)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
            report(output.strip())
            raise RuntimeError("STM32CubeProgrammer timed out. Check the SWD wiring and target power.") from None
    report(output.strip())
    if process.returncode or re.search(r"^\s*Error\s*:", output, re.IGNORECASE | re.MULTILINE):
        raise RuntimeError("STM32CubeProgrammer reported a failure. See the log below.")
    return output


def list_probes(cli, report):
    output = run_programmer(cli, "-l", "st-link-only", report=report)
    serials = re.findall(r"^\s*ST-?LINK\s+(?:SN|Serial Number)\s*:\s*([A-Za-z0-9]+)\s*$", output, re.I | re.M)
    return tuple(dict.fromkeys(serial for serial in serials if PROBE_ID.fullmatch(serial)))


def flash_firmware(cli, serial, image_directory, backup_root, report):
    if not PROBE_ID.fullmatch(serial):
        raise RuntimeError("Select a valid ST-LINK serial number.")
    image = load_image(image_directory)
    backup_root.mkdir(parents=True, exist_ok=True)
    with (backup_root / ".update.lock").open("a+b") as lock:
        try:
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        except PermissionError as error:
            raise RuntimeError("Another firmware update is already in progress.") from error
        return program_board(cli, serial, image, backup_root, report)


def program_board(cli, serial, image, backup_root, report):
    connection = ("-c", "port=SWD", f"sn={serial}", "mode=UR", "freq=1000")
    report("Checking the STM32 device ID…")
    identity = run_programmer(cli, *connection, report=report)
    if not re.search(r"^\s*Device ID\s*:\s*0x0*431\b", identity, re.I | re.M):
        raise RuntimeError("The selected probe is not connected to an STM32F411 (device ID 0x431).")
    size = re.search(r"^\s*Flash size\s*:\s*(\d+)\s*K(?:i)?B(?:ytes)?\b", identity, re.I | re.M)
    if size and int(size[1]) * 1024 != FLASH_SIZE:
        raise RuntimeError("The selected STM32F411 does not have the expected 512 KiB flash.")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_dir = Path(mkdtemp(prefix=f"{stamp}_{serial}_", dir=backup_root))
    partial = backup_dir / "backup.partial.bin"
    backup = backup_dir / "before-update.bin"
    report("Backing up the full 512 KiB flash…")
    run_programmer(cli, *connection, "-q", "-u", FLASH_BASE, hex(FLASH_SIZE), partial, report=report)
    if not partial.is_file() or partial.stat().st_size != FLASH_SIZE:
        raise RuntimeError("The flash backup is incomplete. The existing firmware has not been overwritten.")
    partial.rename(backup)
    backup.with_suffix(".json").write_text(json.dumps({
        "utc": datetime.now(timezone.utc).isoformat(),
        "probe_serial": serial,
        "backup_sha256": hashlib.sha256(backup.read_bytes()).hexdigest(),
        "release_bin_sha256": hashlib.sha256(image).hexdigest(),
    }, indent=2), encoding="utf-8")
    report(f"Recovery backup saved to {backup}")

    with TemporaryDirectory(dir=backup_dir) as staging:
        staging = Path(staging)
        binary = staging / IMAGE_NAME
        binary.write_bytes(image)
        readback = staging / "verify.bin"
        report("Programming the production firmware. Keep the board connected…")
        run_programmer(cli, *connection, "-q", "-d", binary, FLASH_BASE, "-v", report=report)
        report("Checking the programmed bytes…")
        run_programmer(cli, *connection, "-q", "-u", FLASH_BASE, hex(len(image)), readback, report=report)
        if not readback.is_file() or readback.read_bytes() != image:
            raise RuntimeError(f"Flash verification failed. The recovery backup is at {backup}")

    run_programmer(cli, *connection, "-rst", report=report)
    return backup


class FlasherWindow:
    def __init__(self, root, image_directory):
        self.root = root
        self.image_directory = image_directory
        self.backup_root = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "VIS-NIR Spectrometer/firmware-backups"
        self.log_path = self.backup_root.parent / "logs/firmware-flasher.log"
        self.busy = False
        self.events = SimpleQueue()
        self.cli = find_programmer()

        root.title("VIS-NIR Firmware Updater")
        root.minsize(640, 410)
        root.protocol("WM_DELETE_WINDOW", self.close)
        panel = ttk.Frame(root, padding=18)
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Connect a powered STM32F411 spectrometer through ST-LINK (SWD and NRST).",
                  wraplength=600).pack(anchor="w")
        controls = ttk.Frame(panel)
        controls.pack(fill="x", pady=(10, 6))
        self.scan = ttk.Button(controls, text="Find ST-LINK", command=self.scan_probes)
        self.scan.pack(side="left")
        self.probes = ttk.Combobox(controls, state="readonly", width=26)
        self.probes.pack(side="left", padx=8)
        self.probes.bind("<<ComboboxSelected>>", lambda _event: self.update_controls())
        self.flash = ttk.Button(controls, text="Back Up and Flash", command=self.begin_flash)
        self.flash.pack(side="right")
        tools = ttk.Frame(panel)
        tools.pack(fill="x", pady=(0, 6))
        self.browse = ttk.Button(tools, text="Locate CubeProgrammer…", command=self.choose_programmer)
        self.browse.pack(side="left")
        ttk.Button(tools, text="Get CubeProgrammer", command=lambda: webbrowser.open(PROGRAMMER_URL)).pack(
            side="left", padx=8
        )
        self.status = tk.StringVar()
        ttk.Label(panel, textvariable=self.status, wraplength=600).pack(anchor="w", pady=(2, 6))
        log_area = ttk.Frame(panel)
        log_area.pack(fill="both", expand=True)
        self.log = tk.Text(log_area, state="disabled", wrap="word", height=14, width=75)
        scrollbar = ttk.Scrollbar(log_area, command=self.log.yview)
        self.log.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

        self.set_programmer(self.cli)
        root.after(100, self.poll_events)
        if self.cli:
            self.scan_probes()

    def set_programmer(self, cli):
        self.cli = cli
        self.probes.set("")
        self.probes.configure(values=())
        self.status.set("Select Find ST-LINK after connecting the probe." if cli else
                        "Install STM32CubeProgrammer or locate an existing installation.")
        if cli:
            self.append_log(f"Programmer: {cli}")
        self.update_controls()

    def choose_programmer(self):
        file = filedialog.askopenfilename(
            parent=self.root, title="Select STM32_Programmer_CLI.exe",
            filetypes=[("STM32CubeProgrammer CLI", PROGRAMMER_NAME)],
        )
        if file:
            cli = Path(file)
            if cli.name.lower() != PROGRAMMER_NAME.lower():
                messagebox.showerror(self.root.title(), f"Select {PROGRAMMER_NAME}.", parent=self.root)
                return
            self.set_programmer(cli)
            self.scan_probes()

    def update_controls(self):
        self.scan.configure(state="normal" if self.cli and not self.busy else "disabled")
        self.flash.configure(state="normal" if self.cli and self.probes.get() and not self.busy else "disabled")
        self.probes.configure(state="disabled" if self.busy else "readonly")
        self.browse.configure(state="disabled" if self.busy else "normal")

    def close(self):
        if self.busy:
            self.root.bell()
            return
        self.root.destroy()

    def append_log(self, text):
        if text:
            self.log.configure(state="normal")
            self.log.insert("end", text + "\n")
            self.log.see("end")
            self.log.configure(state="disabled")
            try:
                self.log_path.parent.mkdir(parents=True, exist_ok=True)
                with self.log_path.open("a", encoding="utf-8") as stream:
                    stream.write(f"{datetime.now(timezone.utc).isoformat()} {text}\n")
            except OSError:
                pass  # Keep the on-screen log available if the log file cannot be opened.

    def start_work(self, action, work, *args):
        self.busy = True
        self.status.set("Finding ST-LINK probes…" if action == "scan" else "Updating firmware. Keep the board connected.")
        self.update_controls()

        def run():
            try:
                result = work(*args, report=lambda text: self.events.put(("log", text)))
            except (OSError, RuntimeError, ValueError) as error:
                self.events.put(("error", str(error)))
            else:
                self.events.put((action, result))

        Thread(target=run, daemon=True).start()

    def poll_events(self):
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "log":
                    self.append_log(value)
                    continue
                self.busy = False
                if event == "scan":
                    self.probes.configure(values=value)
                    if len(value) == 1:
                        self.probes.current(0)
                    self.status.set("Choose the ST-LINK for your spectrometer, then select Back Up and Flash." if value else
                                    "No ST-LINK detected. Check the USB connection and ST-LINK driver, then try again.")
                elif event == "flash":
                    self.status.set("Firmware verified and the board reset. Close the updater and open the spectrometer.")
                    self.append_log(f"Backup: {value}")
                else:
                    self.status.set(value)
                    self.append_log(value)
                self.update_controls()
        except Empty:
            self.root.after(100, self.poll_events)

    def scan_probes(self):
        self.probes.set("")
        self.probes.configure(values=())
        self.start_work("scan", list_probes, self.cli)

    def begin_flash(self):
        serial = self.probes.get()
        if messagebox.askyesno(
            self.root.title(), f"Back up and install the bundled production firmware using ST-LINK {serial}?\n\n"
            "Close any spectrometer or debugging software first. Keep USB, SWD and target power connected.",
            parent=self.root, default="no",
        ):
            self.start_work("flash", flash_firmware, self.cli, serial, self.image_directory, self.backup_root)


def main():
    image_directory = executable_directory()
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke-test":
        root = tk.Tk()
        root.withdraw()
        root.destroy()
        load_image(image_directory)
        Path(sys.argv[2]).write_text("OK", encoding="utf-8")
        return
    root = tk.Tk()
    FlasherWindow(root, image_directory)
    root.mainloop()


if __name__ == "__main__":
    main()
