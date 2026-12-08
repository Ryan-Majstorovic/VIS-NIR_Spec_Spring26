"""Verify both Windows release artifacts using an interactive display."""
import argparse
import hashlib
import json
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory

from build import smoke_test as launch_portable
from build_setup import smoke_test as install_launch_uninstall


def verify(package, *, require_qe_import=False):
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
            if require_qe_import:
                result = json.loads((Path(temp) / "qe-import-result.json").read_text(encoding="utf-8"))
                if result["source"] != "release-grating.csv":
                    raise ValueError(f"{asset.name}: imported CSV did not survive saving calibration")
                for field, expected in (("wavelengths_nm", (500, 502.5, 505)),
                                        ("live_gain", (2, 8/3, 4)),
                                        ("recorded_counts", (200, 800/3, 400))):
                    if not all(isclose(a, b, rel_tol=1e-6) for a, b in zip(result[field], expected, strict=True)):
                        raise ValueError(f"{asset.name}: expected {field} {expected}, got {result[field]}")
                print(f"Verified packaged CSV import: {asset.name} {result}", flush=True)
        print(f"Passed: {asset.name}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("--require-qe-import", action="store_true")
    args = parser.parse_args()
    verify(args.package, require_qe_import=args.require_qe_import)
