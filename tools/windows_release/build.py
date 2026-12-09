"""Freeze and verify the portable Windows release from a production firmware build."""

import argparse
import hashlib
from importlib.metadata import distributions
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from firmware_flasher import IMAGE_NAME, load_image
from smoke_process import run_smoke_process


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FIRMWARE_SOURCE = ROOT / "CCD-Driver-Code/STM32F411_Basic"
PYTHON_GUI = ROOT / "PythonGUI"
LAUNCHER = "VIS-NIR Spectrometer.exe"


def freeze(package_dir, build_dir):
    common = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--distpath", str(build_dir / "dist")]
    # PyInstaller imports collected packages in a child process to locate DLLs.
    # Keep those imports headless. The frozen app selects its real drivers at launch.
    analysis_env = dict(os.environ, KIVY_WINDOW="none", KIVY_GL_BACKEND="mock", SDL_VIDEODRIVER="dummy")
    subprocess.run(common + ["--workpath", str(build_dir / "app"), "vis_nir_spec.spec"],
                   cwd=PYTHON_GUI, env=analysis_env, check=True)
    shutil.copytree(build_dir / "dist/VISNIRSpectrometer", package_dir / "app")

    for entry, exe, destination in (
        ("launcher.py", Path(LAUNCHER), package_dir),
        ("firmware_flasher.py", Path("FirmwareFlasher.exe"), package_dir / "firmware"),
    ):
        icon_args = ["--icon", str(PYTHON_GUI / "assets/vis-nir.ico")] if entry == "launcher.py" else []
        subprocess.run(common + [
            "--workpath", str(build_dir / exe.stem), "--specpath", str(build_dir),
            "--onefile", "--windowed", "--noupx", *icon_args, "--name", exe.stem, str(HERE / entry),
        ], cwd=HERE, check=True)
        shutil.copy2(build_dir / "dist" / exe, destination / exe)


def copy_notices(package_dir):
    notices = package_dir / "licenses"
    notices.mkdir()
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", notices / "Python.txt")
    for relative in (
        "Drivers/CMSIS", "Drivers/CMSIS/Device/ST/STM32F4xx", "Drivers/STM32F4xx_HAL_Driver",
        "Middlewares/ST/STM32_USB_Device_Library",
    ):
        source = FIRMWARE_SOURCE / relative / "LICENSE.txt"
        shutil.copy2(source, notices / f"{source.parent.name}.txt")

    for distribution in distributions():
        name = distribution.metadata["Name"]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", name or ""):
            continue
        license_files = (
            path for path in (distribution.files or ())
            if path.name.upper().startswith(("LICENSE", "LICENCE", "COPYING", "NOTICE"))
            and path.suffix.lower() not in {".py", ".pyc"}
        )
        for index, path in enumerate(license_files, start=1):
            source = distribution.locate_file(path)
            if source.is_file():
                shutil.copy2(source, notices / f"{name}-{index}-{path.name}.txt")


def smoke_test(archive_path, workspace):
    extracted = workspace / "Extracted release with spaces"
    with ZipFile(archive_path) as archive:
        archive.extractall(extracted)
    env = os.environ.copy()
    env["LOCALAPPDATA"] = str(workspace / "AppData")
    env["KIVY_HOME"] = str(workspace / "Kivy")
    Path(env["KIVY_HOME"]).mkdir()
    result = workspace / "launch-result.txt"
    # Launch from a different working directory, as when opening a shortcut.
    try:
        returncode = run_smoke_process(
            [str(extracted / LAUNCHER), "--smoke-test", str(result)], cwd=workspace, env=env, timeout=165,
        )
        status = result.read_text(encoding="utf-8") if result.is_file() else "The launcher did not report a result."
        if returncode or status != "OK":
            raise RuntimeError(status)
    except (RuntimeError, subprocess.TimeoutExpired):
        for log in sorted(workspace.rglob("*.log")):
            print(f"--- {log.name} ---", file=sys.stderr)
            print(log.read_text(encoding="utf-8", errors="replace")[-6000:], file=sys.stderr)
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Release tag or preview version for the asset filename.")
    parser.add_argument("--firmware", type=Path, required=True, help="Directory from build_ccd_firmware.py.")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--defer-display-check", action="store_true",
                        help="Run packaged startup later on the release display runner.")
    args = parser.parse_args()
    if os.name != "nt" or platform.machine().upper() not in {"AMD64", "X86_64"} or sys.maxsize <= 2**32:
        parser.error("Build the package with 64-bit Python on Windows x64.")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", args.version):
        parser.error("Use a version such as v1.0.0 or preview-42.")
    load_image(args.firmware)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    asset = f"VIS-NIR-Spectrometer-{args.version}-windows-x64.zip"

    with TemporaryDirectory(dir=output, prefix="build-") as path:
        workspace = Path(path)
        package_dir = workspace / "package"
        firmware_dir = package_dir / "firmware"
        firmware_dir.mkdir(parents=True)
        for name in (IMAGE_NAME, "manifest.json"):
            shutil.copy2(args.firmware / name, firmware_dir / name)
        shutil.copy2(HERE / "Quick Start.txt", package_dir / "Quick Start.txt")
        (package_dir / "VERSION.txt").write_text(args.version + "\n", encoding="utf-8")
        copy_notices(package_dir)
        freeze(package_dir, workspace / "pyinstaller")

        archive_path = workspace / asset
        with ZipFile(archive_path, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
            for file in sorted(package_dir.rglob("*")):
                if file.is_file():
                    archive.write(file, file.relative_to(package_dir))
        if not args.defer_display_check:
            smoke_test(archive_path, workspace)
        with archive_path.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        archive_path.replace(output / asset)
        (output / f"{asset}.sha256").write_text(f"{checksum}  {asset}\n", encoding="ascii")
    print(output / asset)


if __name__ == "__main__":
    main()
