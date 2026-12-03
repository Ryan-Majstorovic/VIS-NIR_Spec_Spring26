"""Turn the verified portable Windows ZIP into a single installer with firmware tools."""

import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from firmware_flasher import IMAGE_NAME, load_image


HERE = Path(__file__).resolve().parent


def build_setup(archive, compiler, output):
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output, prefix="setup-build-") as staging:
        workspace = Path(staging)
        payload = workspace / "payload"
        with ZipFile(archive) as bundle:
            bundle.extractall(payload)
        version = (payload / "VERSION.txt").read_text(encoding="utf-8").strip()
        if not re.fullmatch(r"(?:v[0-9][A-Za-z0-9._-]*|preview-[A-Za-z0-9][A-Za-z0-9._-]*)", version):
            raise ValueError("Use a portable ZIP built for a release tag or a preview build.")
        load_image(payload / "firmware")

        subprocess.run([
            str(compiler), f"/DAppVersion={version.removeprefix('v')}", f"/DPayloadDirectory={payload}",
            f"/DOutputDirectory={workspace}", str(HERE / "install.iss"),
        ], check=True)
        name = f"VIS-NIR-Spectrometer-{version}-windows-x64-setup"
        subprocess.run([
            sys.executable, "-m", "PyInstaller", "--noconfirm", "--onefile", "--windowed", "--noupx",
            "--name", name, "--distpath", str(workspace), "--specpath", str(workspace),
            "--workpath", str(workspace / "pyinstaller"),
            "--add-data", f"{workspace / 'InstallSpectrometer.exe'}:.",
            "--add-data", f"{payload / 'firmware' / IMAGE_NAME}:firmware",
            "--add-data", f"{payload / 'firmware' / 'manifest.json'}:firmware",
            str(HERE / "setup_menu.py"),
        ], check=True)

        executable = workspace / f"{name}.exe"
        result = workspace / "setup-result.txt"
        env = os.environ.copy()
        env["LOCALAPPDATA"] = str(workspace / "AppData")
        env["KIVY_HOME"] = str(workspace / "Kivy")
        Path(env["KIVY_HOME"]).mkdir()
        try:
            subprocess.run([str(executable), "--smoke-test", str(result)], check=True, env=env, timeout=280)
            status = result.read_text(encoding="utf-8") if result.is_file() else "The setup did not report a result."
            if status != "OK":
                raise RuntimeError(status)
        except (RuntimeError, subprocess.SubprocessError):
            for log in workspace.rglob("*.log"):
                print(f"--- {log.name} ---", file=sys.stderr)
                print(log.read_text(encoding="utf-8", errors="replace")[-4500:], file=sys.stderr)
            raise

        with executable.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        executable.replace(output / executable.name)
        (output / f"{executable.name}.sha256").write_text(f"{checksum}  {executable.name}\n", encoding="ascii")
        print(output / executable.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", type=Path, required=True)
    parser.add_argument("--iscc", type=Path, required=True, help="Path to the Inno Setup compiler executable.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build_setup(args.package.resolve(strict=True), args.iscc.resolve(strict=True), args.output.resolve())


if __name__ == "__main__":
    main()
