"""Verify both Windows release artifacts using an interactive display."""
import argparse
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory

from build import smoke_test as launch_portable
from build_setup import smoke_test as install_launch_uninstall


def verify(package):
    package = package.resolve(strict=True)
    if package.suffix.lower() != ".zip":
        raise ValueError("Expected the portable ZIP")
    installer = package.with_name(package.stem + "-setup.exe")
    for asset in (package, installer):
        with asset.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        expected = Path(str(asset) + ".sha256").read_text(encoding="ascii").strip()
        if expected != f"{digest}  {asset.name}":
            raise ValueError(f"Checksum mismatch for {asset.name}")
    for asset, check in ((package, launch_portable), (installer, install_launch_uninstall)):
        with TemporaryDirectory() as temp:
            check(asset, Path(temp))
        print(f"Passed: {asset.name}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    verify(parser.parse_args().package)
